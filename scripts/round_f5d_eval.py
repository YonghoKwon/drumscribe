"""Replay saved transcriptions and development or confirmation waveforms on CPU."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.practice.file_alignment import align, needs_precise, precise_alignment, verify_recording
from scripts import round_f5_eval as f5, round_f5c_eval as f5c


def grade(case, wave, rate):
    score = case['score']
    fast = align(score, wave, rate)
    precise = precise_alignment(score, case['performance'])
    direct = not needs_precise(score, fast)
    result = fast if direct else verify_recording(score, wave, rate, fast, precise)
    row = f5c.measure(case, result)
    row.update(direct=direct, previous_direct=fast['confident'])
    if case['kind'] == 'positive' and result['confident']:
        row['max_ms'] = float(1000 * max(abs(np.subtract(result['times'], case['times']))))
    return f5c.measure(case, precise), row


def seed_rows(task):
    split, first, seed = task
    mismatch = []
    folder = ROOT / 'var/qa/round-f5d' / f'mismatch-{split}'
    for mix in range(2):
        stem = f'{first}-mismatch-{mix}'
        case = json.loads((folder / (stem + '.json')).read_bytes())
        if (case['seed'], case['kind'], case['mixed'], case['audio']) != (first, 'positive', bool(mix), stem+'.flac'):
            raise ValueError(f'Unexpected case {stem}')
        notation = case['score']['notation']
        if not notation.get('bars'):
            beats, unit = map(int, notation['time_signature'].split('/'))
            notation['bars'] = [dict(ticks=beats*16/unit, bpm=notation['bpm'])] * notation['measure_count']
        wave, rate = sf.read(folder / case['audio'], dtype='float32')
        mismatch.append(grade(case, wave, rate)[1])

    f5.OUT = ROOT / 'var/qa/round-f5b'
    cases = [f5c.load_case(f5c.OUT / f'perf-{split}', seed, label)
             for label in ('positive-0', 'positive-1', 'other', 'nodrum')]
    drum, backing, truth, times = f5.render(cases[0]['score'], seed)
    other, accompaniment, _, _ = f5.render(cases[3]['score'], seed)
    rows = []
    for case, wave in zip(cases, (drum, drum+backing, other+accompaniment, accompaniment)):
        if case['kind'] == 'positive' and not (np.array_equal(case['truth'], truth) and
                                               np.array_equal(case['times'], times)):
            raise ValueError(f'Waveform truth mismatch for seed {seed}')
        rows.append(grade(case, wave, f5.RATE))
    return mismatch, rows


def evaluate(split):
    n, first, legacy = (60, 3000, 0) if split == 'dev' else (20, 4000, 2000)
    mismatch, precise, staged = [], [], []
    with ProcessPoolExecutor(max_workers=4) as pool:
        for cases, pairs in pool.map(seed_rows, [(split, first+i, legacy+i) for i in range(n)]):
            mismatch.extend(cases)
            for p, s in pairs:
                precise.append(p)
                staged.append(s)
    return mismatch, precise, staged


def report(split, mismatch, precise, staged):
    accepted = [r for r in mismatch if r['complete']]
    errors = [ms for r in accepted for ms in r['errors']]
    median = np.median(errors) if errors else float('inf')
    slips = sum(r['max_ms'] > 60 for r in accepted)
    count, total = len(accepted), len(mismatch)
    p, s = f5c.summarize(precise), f5c.summarize(staged)
    negatives = p['negatives'] + s['negatives']
    positives = [r for r in staged if r['kind'] == 'positive']
    before = sum(r['previous_direct'] for r in positives)
    after = sum(r['direct'] for r in positives)
    n = p['count']
    gates = {}
    detail = f'완료 {count}/{total}, 60ms 초과 {slips}, 완료 음 오차 중앙값 {median:.2f}ms'
    if split == 'dev':
        gates['D1'] = (not slips and median <= 20, detail)
        gates['D2'] = (count/total >= .60, f'완료 {count}/{total}, 불확실 {total-count}')
        m, q = p['timing'][0]
        passed = p['completed']/n >= .95 and m <= 20 and q <= 60 and not any(negatives) and (before-after)/n <= .05
        gates['D3'] = (passed, f"정밀 완료 {p['completed']}/{n}, 음 오차 중앙값/P95 {m:.2f}/{q:.2f}ms, "
                       f"정밀·두 단계의 다른 곡/무드럼 완료 {negatives}, 빠른 단독 {before}/{n} → {after}/{n}")
    else:
        c3 = (all(m <= 20 and q <= 60 for m, q in s['timing'][1:]) and s['start']/n >= .95
              and s['slips'] == 0 and not any(s['negatives']))
        c4 = p['completed']/n >= .90 and not any(p['negatives'])
        timing = ', '.join(f'{m:.2f}/{q:.2f}' for m, q in s['timing'][1:])
        gates['H1'] = (not slips and count/total >= .50 and c3 and c4,
                       f"{detail}, C3 {c3} (무반주·반주 중앙값/P95 {timing}ms, 시작 {s['start']}/{n}, "
                       f"마디 이탈 {s['slips']}, 음성 완료 {s['negatives']}), C4 {c4} "
                       f"(정밀 {p['completed']}/{n}, 음성 완료 {p['negatives']})")
    print('| 게이트 | 판정 | 측정 |\n|---|---|---|')
    for name in ('G1', 'D1', 'D2', 'D3', 'H1', 'R1', 'V1'):
        if name in gates:
            passed, info = gates[name]
            print(f"| {name} | {'PASS' if passed else 'FAIL'} | {info} |")
        else:
            print(f'| {name} | 미측정 | 이 실행의 측정 대상 밖 |')
    return all(passed for passed, _ in gates.values())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('split', choices=['dev', 'holdout'])
    split = parser.parse_args().split
    sys.exit(0 if report(split, *evaluate(split)) else 1)
