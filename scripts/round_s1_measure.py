"""Measure photo imports once per generated PDF, retaining failures and missing bars."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path
import subprocess
import time
import traceback

import cv2
from backend.app.scores.importer import read_pdf
from scripts.round14_common import load, sha, write
from scripts.round16_compare import ROOT
from scripts.round16b_compare import evaluate
from scripts.round23_measure import development
from scripts.round_s1_raster import LEVELS, raster_pdf

OUT = Path('var/qa/s1')


def real_result(score, ref, engraving):
    # The scan reference names drums. Heights use the same arrangement's
    # independently transcribed staff positions (top line = 0).
    steps = dict(kick=7, floor_tom=5, snare=3, mid_tom=2, high_tom=1,
                 ride=0, closed_hat=-1, open_hat=-1, crash=-2)
    p1 = (score['bpm'] == ref['bpm'] and score['unfolded_order'] == ref['unfolded_order']
          and score['written_measure_count'] == ref['written_total_measures']
          and [b['time_signature'] for b in score['bars']] == [b['time_signature'] for b in ref['bars']])
    detailed = evaluate(score, engraving)
    result = dict(p1=p1, position_onset=0, performance=0, notation=0, silent=0,
                  total=max(len(ref['bars']),len(score['bars'])))
    for i in range(result['total']):
        if i >= min(len(score['bars']),len(ref['bars'])):
            result['silent'] += i >= len(score['bars']) or not score['bars'][i]['review']
            continue
        bar, target = score['bars'][i], ref['bars'][i]
        want_positions, got_positions = Counter(), Counter()
        want_hits, got_hits = Counter(), Counter()
        for h in target['hits']:
            when = Fraction(h.get('anchor_quarter_beats') or h['position_quarter_beats'])
            want_positions[steps[h['instrument']],when] += 1
            want_hits[h['instrument'],when,bool(h.get('grace'))] += 1
        for e in target['notation_events']:
            if e.get('attack') is False:
                want_positions[steps[e['instrument']],Fraction(e['position_quarter_beats'])] += 1
        for h in [*bar['hits'],*bar.get('tie_continuations',[])]:
            when = Fraction(h['nominal_start'])
            got_positions[h['source_step'],when] += 1
            if h.get('new_attack',True):
                got_hits[h['instrument'],Fraction(h['played_start']),False] += 1
            for g in h.get('graces',[]):
                got_positions[g['source_step'],when] += 1
                got_hits[g.get('instrument',h['instrument']),when,True] += 1
        position = want_positions == got_positions
        performance = got_hits == want_hits
        notation = position and performance and detailed['written_states'][i][1] == 'exact'
        result['position_onset'] += position
        result['performance'] += performance
        result['notation'] += notation
        result['silent'] += not notation and not bar['review']
    return result


def confirmation():
    for group in ('ms3-holdout10', 'ms3-holdout11'):
        refs = sorted((ROOT / (group+'-ref')).glob('*.reference.json'))
        assert len(refs) == 3
        for ref in refs:
            key = ref.name.removesuffix('.reference.json')
            yield key, ROOT / group / (key+'.pdf'), ref


def run(task):
    group, key, original, reference, strength, seed = task
    cv2.setNumThreads(1)
    folder = OUT/group/key/strength
    folder.mkdir(parents=True, exist_ok=False)
    path = folder/'scan.pdf'
    row = dict(key=key, strength=strength, seed=seed, stages=[])
    ref = load(reference)
    row['expected'] = len(ref['play_order'])
    try:
        row['geometry'] = raster_pdf(original, path, strength, seed)
        row['sha256'] = sha(path)
        start = time.perf_counter()
        score = read_pdf(path, retain_notation=True, scan_timings=row['stages'])
        row['elapsed'] = time.perf_counter()-start
        if group == 'confirm':
            write(folder/'score.json', score)
        row['bpm'] = score['bpm']
        row['bars'] = len(score['bars'])
        result = evaluate(score, ref)
        for field in ('p1','position_onset','performance','notation','total'):
            row[field] = result[field]
        # Missing visits have no measure to show a review on. Include them.
        flagged_wrong = 0
        for i, bar in enumerate(score['bars']):
            n = bar['source_measure']
            correct = (i < row['expected'] and n <= len(ref['measures']) and
                       ref['measures'][n-1]['source_bar'] == ref['play_order'][i] and
                       result['written_states'][n-1][1] == 'exact')
            flagged_wrong += bool(not correct and bar['review'])
        row['flagged_wrong'] = flagged_wrong
        row['silent'] = row['total']-row['notation']-flagged_wrong
    except Exception:
        row['error'] = traceback.format_exc()
    write(folder/'result.json', row)
    return key, strength, row.get('position_onset'), row.get('error','').splitlines()[-1:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('group', choices=['real','dev','confirm'])
    parser.add_argument('--commit')
    args = parser.parse_args()
    if args.group == 'real':
        ref = load(ROOT/'scan-geudae/reference.json')
        original = Path(ref['source']['source_path'])
        assert sha(original) == ref['source']['sha256']
        timings = []
        start = time.perf_counter()
        score = read_pdf(original, retain_notation=True, scan_timings=timings)
        elapsed = time.perf_counter()-start
        write(OUT/'real.json',score)
        write(OUT/'real-times.json',timings)
        write(OUT/'real-elapsed.json',elapsed)
        write(OUT/'real-result.json',real_result(score,ref,load(ROOT/'talkfile-ref-v2/geudae.reference.json')))
        return
    if args.group == 'confirm':
        head = subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip()
        if head != args.commit or subprocess.call(['git','diff','--quiet','HEAD','--','backend','scripts']):
            raise RuntimeError('Confirmation requires the clean, pinned implementation')
        rows = list(confirmation())
        levels = ('weak','medium')
        workers = 1
        # An interrupted confirmation leaves a receipt and cannot be repeated.
        with (OUT/'confirmation.lock').open('x', encoding='utf8') as marker:
            marker.write(head+'\n')
    else:
        rows = list(development())
        assert len(rows) == 33
        levels = LEVELS
        workers = 3
    tasks = [(args.group, *row, strength, 1500+10*i)
             for i,row in enumerate(rows) for strength in levels]
    with ProcessPoolExecutor(workers) as pool:
        for result in pool.map(run, tasks):
            print(result, flush=True)


if __name__ == '__main__':
    main()
