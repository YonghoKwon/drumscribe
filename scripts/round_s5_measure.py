"""Measure silent errors on the original S4 rasters and the next sealed group."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import zip_longest
from pathlib import Path

from scripts import round_s4_measure as s4
from scripts.round16b_compare import read_heads
from scripts.round14_common import load, write

OUT = Path('var/qa/s5')
S4_OUT = s4.OUT


def development(tag, keys, levels):
    yield from s4.development(tag, keys, levels)
    for i, row in enumerate(s4.s3.pairs('ms3-holdout14')):
        if keys and row[0] not in keys:
            continue
        for level in levels:
            cache = S4_OUT/'confirm'/row[0]/level
            if not (cache/'scan.pdf').is_file():
                cache = OUT/'development-rasters'/row[0]/level
            yield tag, *row, level, 1500+10*i, cache


def stats(score, ref, evaluation):
    row = s4.stats(score, ref, evaluation)
    questions = {q['id'] for q in score['questions']}
    measures = {m['source_bar']: (i, m) for i, m in enumerate(ref['measures'], 1)}
    silent = Counter()
    for bar, source in zip_longest(score['bars'], ref['play_order']):
        if bar and any(r.get('question') not in questions for r in bar['review']):
            continue
        if not bar or source not in measures or bar['source_measure'] != measures[source][0]:
            silent['structure'] += 1
            silent['position'] += 1
            continue
        target = measures[source][1]
        expected = Counter((h['staff_step'], Fraction(h['nominal'])) for h in target['heads'])
        try:
            actual = Counter(h[:2] for h in read_heads(bar))
        except (KeyError, ValueError, TypeError):
            actual = None
        silent['position'] += actual != expected
        silent['meter'] += bar['time_signature'] != target['meter']
    row['silent_critical'] = dict(silent)
    return row


def run(task):
    return s4.run(task, output=OUT, statistics=stats)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('tag', choices=['after','before','trial','confirm','real'])
    parser.add_argument('--keys', nargs='+')
    parser.add_argument('--levels', nargs='+', choices=s4.prior.LEVELS, default=list(s4.prior.LEVELS))
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--commit')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.tag == 'confirm':
        s4.OUT = OUT
        s4.confirm(args.commit, 'ms3-holdout15', run)
    elif args.tag == 'real':
        s4.OUT = OUT
        s4.real()
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            for result in pool.map(run, development(args.tag, args.keys, args.levels)):
                print(result, flush=True)
