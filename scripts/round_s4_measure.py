"""Measure review precision on unfolded visits and admit a single pinned holdout."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from fractions import Fraction
from itertools import zip_longest
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

if os.environ.get('S4_BASELINE'):
    sys.path.insert(0, os.environ['S4_BASELINE'])

import cv2
from scripts import round_s3_measure as s3
from scripts.round14_common import load, sha, write
from scripts.round16_compare import NAMES

prior = s3.s2.prior
OUT = Path('var/qa/s4')


def stats(score, ref, ev):
    reasons = defaultdict(lambda: [0, 0, 0])
    causes = Counter()
    flags = tp = predicted = wanted = 0
    index = {m['source_bar']: i for i, m in enumerate(ref['measures'])}
    questions = {q['id'] for q in score['questions']}
    for bar, target in zip_longest(score['bars'], ref['play_order']):
        i = index.get(target)
        aligned = bar and i is not None and bar['source_measure'] == i + 1
        cause = ev['written_states'][i][1] if aligned else 'structure'
        wrong = cause != 'exact'
        reviews = [r['reason'] for r in bar['review'] if r.get('question') not in questions] if bar else []
        flags += bool(reviews)
        causes[cause, bool(reviews)] += 1
        for reason, count in Counter(reviews).items():
            row = reasons[reason]
            row[0] += count
            row[1] += 1
            row[2] += wrong
        expected = Counter()
        actual = Counter()
        if i is not None:
            for h in ref['measures'][i]['heads']:
                if h.get('tie') not in ('stop','continue') and NAMES.get(h['conventional']) == 'open_hat':
                    expected[h['staff_step'], Fraction(h['nominal'])] += 1
        if bar:
            for h in bar['hits']:
                if h['instrument'] == 'open_hat' and h.get('new_attack', True):
                    actual[8-h['source_step'], Fraction(h['nominal_start'])] += 1
        predicted += actual.total()
        wanted += expected.total()
        if aligned:
            tp += (expected & actual).total()
    return dict(reasons=dict(reasons), flags=flags, correct_flag=causes['exact',True],
                silent=sum(v for (c,f),v in causes.items() if c!='exact' and not f),
                causes={c:causes[c,True]+causes[c,False] for c,_ in causes},
                silent_causes={c:v for (c,f),v in causes.items() if c!='exact' and not f},
                hats=[tp,predicted,wanted])


def run(task, output=None, statistics=stats):
    tag, key, original, reference, level, seed, cache = task
    cv2.setNumThreads(1)
    folder = (output or OUT)/tag/key/level
    path = cache/'scan.pdf'
    if not path.is_file():
        write(cache/'geometry.json', prior.raster_pdf(original, path, level, seed))
    ref = load(reference)
    stages = []
    start = time.perf_counter()
    score = prior.read_pdf(path, retain_notation=True, scan_timings=stages)
    elapsed = time.perf_counter()-start
    if tag == 'confirm':
        write(folder/'score.json', score)
    ev = prior.evaluate(score, ref)
    row = {k:ev[k] for k in ('p1','position_onset','performance','notation','total')}
    row.update(statistics(score,ref,ev), elapsed=elapsed, stages=stages, sha256=sha(path))
    write(folder/'result.json',row)
    return key,level,row['notation'],row['correct_flag'],row['silent'],row['hats']


def development(tag, keys, levels):
    for task in s3.development(tag,keys):
        if task[4] in levels:
            yield task[:-1]
    for i,row in enumerate(s3.pairs('ms3-holdout13')):
        if keys and row[0] not in keys:
            continue
        for level in levels:
            cache = s3.OUT/'confirm'/row[0]/level
            if not (cache/'scan.pdf').exists():
                cache = OUT/'development-rasters'/row[0]/level
            yield tag,*row,level,1500+10*i,cache


def confirm(commit, group="ms3-holdout14", runner=run):
    head = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if os.environ.get('S4_BASELINE') or head != commit or subprocess.check_output(['git','status','--porcelain','--','backend','frontend','scripts']):
        raise ValueError('Clean pinned implementation required')
    marker = s3.ROOT/(group+'-prep-done.json')
    manifest = load(marker)
    rows = list(s3.pairs(group))
    for _,pdf,ref in rows:
        source = load(ref)['source_pdf']
        if (sha(ref) != manifest['sha256'][ref.relative_to(s3.ROOT).as_posix()] or
                source['filename'] != pdf.name or source['sha256'] != sha(pdf)):
            raise ValueError(f'Preparation hash mismatch for {ref.name}')
    if (OUT/'confirm').exists():
        raise FileExistsError(OUT/'confirm')
    with (OUT/'confirmation.lock').open('x',encoding='utf8') as lock:
        lock.write(f'{head}\n{datetime.now().astimezone().isoformat()}\n{sha(marker)}\n')
    write(OUT/'prep.json', manifest)
    failures = []
    for i,row in enumerate(rows):
        for level in ('weak','medium'):
            folder = OUT/'confirm'/row[0]/level
            try:
                print(runner(('confirm',*row,level,1500+10*i,folder)),flush=True)
            except Exception:
                failures.append((row[0],level))
                write(folder/'failure.json',dict(error=traceback.format_exc()))
    if failures:
        raise RuntimeError(f'Unmeasured confirmation cases: {failures}')


def real():
    prior.OUT = OUT
    sys.argv[1:] = ['real']
    prior.main()
    score = load(OUT/'real.json')
    ref = load(s3.ROOT/'talkfile-ref-v2/geudae.reference.json')
    ev = prior.evaluate(score,ref)
    row = load(OUT/'real-result.json')
    if (row['position_onset'],row['performance'],row['notation']) != (ev['position_onset'],ev['performance'],ev['notation']):
        raise ValueError('Photograph and engraving reference disagree on visit totals')
    row.update(stats(score,ref,ev),elapsed=load(OUT/'real-elapsed.json'),stages=load(OUT/'real-times.json'))
    write(OUT/'real-result.json',row)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('tag')
    parser.add_argument('--keys',nargs='+')
    parser.add_argument('--levels',nargs='+',default=list(prior.LEVELS))
    parser.add_argument('--workers',type=int,default=3)
    parser.add_argument('--commit')
    args = parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if args.tag == 'confirm':
        confirm(args.commit)
    elif args.tag == 'real':
        real()
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            for result in pool.map(run, development(args.tag,args.keys,args.levels)):
                print(result,flush=True)
