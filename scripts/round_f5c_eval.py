"""CPU-only replay of the frozen F5C transcriptions and their F5 waveforms."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.practice.file_alignment import align, precise_alignment, reconcile_alignment
from scripts import round_f5_eval as f5

OUT = ROOT / 'var/qa/round-f5c'


def load_case(folder, seed, label):
    row = json.loads((folder / f'{seed}-{label}.json').read_bytes())
    if row['seed'] != seed or row['kind'] != label.split('-')[0]:
        raise ValueError(f'Unexpected case: {seed}-{label}')
    score = row['score']
    notation = score['notation']
    if not notation.get('bars'):
        beats, unit = map(int, notation['time_signature'].split('/'))
        notation['bars'] = [dict(ticks=beats*16/unit, bpm=notation['bpm'])] * notation['measure_count']
    return row


def measure(case, result):
    row = dict(kind=case['kind'], complete=result['confident'], score=result.get('confidence_score'))
    if case['kind'] == 'positive':
        row.update(mixed=case['mixed'], errors=[], start_ok=False, bar_slip=False)
        if 'times' in result:
            truth = np.array(case['truth'])
            times = np.array(case['times'])
            delta = np.abs(result['times'] - times)
            errors = abs(np.interp(truth[:, 0], result['ticks'], result['times']) - truth[:, 1])
            row.update(errors=(1000*errors).tolist(), start_ok=bool(delta[0] <= .050),
                       bar_slip=bool(result['confident'] and np.any(delta >= np.r_[np.diff(times), np.diff(times)[-1]])))
    return row


def evaluate(split, precise_only):
    f5.OUT = ROOT / 'var/qa/round-f5b'  # Same read-only acoustic kit as the cache producer.
    folder = OUT / f'perf-{split}'
    seeds = range(60) if split == 'dev' else range(2000, 2020)
    precise_rows, staged_rows = [], []
    for seed in seeds:
        cases = [load_case(folder, seed, label) for label in ('positive-0', 'positive-1', 'other', 'nodrum')]
        if not precise_only:
            drum, backing, truth, times = f5.render(cases[0]['score'], seed)
            negative_drum, negative_backing, _, _ = f5.render(cases[3]['score'], seed)
            waveforms = [drum, drum+backing, negative_drum+negative_backing, negative_backing]
        for i, case in enumerate(cases):
            result = precise_alignment(case['score'], case['performance'])
            precise_rows.append(measure(case, result))
            if precise_only:
                continue
            if i < 2 and (case['mixed'] != bool(i) or not np.array_equal(case['truth'], truth)
                          or not np.array_equal(case['times'], times)):
                raise ValueError(f'Render does not match stored truth: {seed}-{i}')
            fast = align(case['score'], waveforms[i], f5.RATE)
            staged = fast if fast['confident'] else reconcile_alignment(fast, result)
            staged_rows.append(measure(case, staged))
    return precise_rows, staged_rows


def summarize(rows):
    positives = [r for r in rows if r['kind'] == 'positive']
    timing = []
    for group in (positives, [r for r in positives if not r['mixed']], [r for r in positives if r['mixed']]):
        errors = [ms for r in group for ms in r['errors']]
        # A missing map cannot supply the required note timings for this group.
        complete_maps = all(r['errors'] for r in group)
        timing.append(np.percentile(errors, [50, 95]) if errors and complete_maps else [float('inf')]*2)
    negatives = [sum(r['complete'] for r in rows if r['kind'] == kind) for kind in ('other', 'nodrum')]
    return dict(count=len(positives), notes=sum(len(r['errors']) for r in positives),
                completed=sum(r['complete'] for r in positives),
                timing=timing, negatives=negatives, start=sum(r['start_ok'] for r in positives),
                slips=sum(r['bar_slip'] for r in positives))


def report(split, precise, staged):
    p = summarize(precise)
    count, completed = p['count'], p['completed']
    def gate(name, passed, details):
        verdict = '미측정' if passed is None else 'PASS' if passed else 'FAIL'
        print(f'| {name} | {verdict} | {details} |')
    def timing(values):
        return ' / '.join(f'{v:.2f}' for v in values)
    print('| 게이트 | 판정 | 실측 |\n|---|---|---|')
    if split == 'dev':
        median, p95 = p['timing'][0]
        gate('C1', completed/count >= .95 and median <= 20 and p95 <= 60,
             f"정밀 완료 {completed}/{count}, {p['notes']}타 오차 중앙값 / P95 {timing((median, p95))} ms")
        high = max(r['score'] for r in precise if r['kind'] == 'other')
        low = min(r['score'] for r in precise if r['kind'] == 'positive')
        n = summarize(staged)['negatives'] if staged else None
        gate('C2', not any(p['negatives'] + n) if staged else None,
             f"다른 곡·무드럼 완료 정밀 {p['negatives']}, 두 단계 {n}, 다른 곡 최고 {high:.5f}, 양성 최저 {low:.5f}, 간격 {low-high:+.5f}")
    else:
        if staged:
            s = summarize(staged)
            accurate = all(m <= 20 and q <= 60 for m, q in s['timing'][1:])
            gate('C3', accurate and s['start']/count >= .95 and s['slips'] == 0 and not any(s['negatives']),
                 f"무반주·반주 음 오차 {timing(s['timing'][1])}, {timing(s['timing'][2])} ms, "
                 f"시작 50 ms 이내 {s['start']}/{count}, 한 마디 이탈 완료 {s['slips']}, 음성 완료 {s['negatives']}")
        else:
            gate('C3', None, '정밀 단독 모드')
        gate('C4', completed/count >= .90 and not any(p['negatives']),
             f"정밀 완료 {completed}/{count}, 음성 완료 {p['negatives']}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('split', choices=['dev', 'holdout'])
    parser.add_argument('--precise-only', action='store_true')
    args = parser.parse_args()
    report(args.split, *evaluate(args.split, args.precise_only))
