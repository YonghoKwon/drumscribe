"""Evaluate the expanded scan development set and one pinned confirmation run."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from fractions import Fraction
from itertools import product, zip_longest
from pathlib import Path

from scripts import round_s5_measure as s5
from backend.app.scores.interpretation import applies, apply_answer, heads
from scripts.round16_compare import NAMES
from scripts.round16b_compare import compare_bar, measures_with_hand_directions

OUT = Path("var/qa/s6")


def development(tag, keys, levels):
    yield from s5.development(tag, keys, levels)
    for index, row in enumerate(s5.s4.s3.pairs("ms3-holdout15")):
        key = row[0]
        if keys and key not in keys:
            continue
        for level in levels:
            cache = s5.OUT / "confirm" / key / level
            if not (cache / "scan.pdf").is_file():
                cache = OUT / "development-rasters" / key / level
            yield tag, *row, level, 1500 + 10 * index, cache


def question_covers(bar, target, questions):
    # Require one consistent answer per question within the visit. Keep
    # unrelated ambiguities, rests and notation differences in the error count.
    for choices in product(*(q['choices'] for q in questions)):
        trial = deepcopy(dict(bars=[bar],questions=questions))
        for question, choice in zip(trial['questions'],choices):
            apply_answer(trial,question,choice)
        candidate = trial['bars'][0]
        adjusted = []
        for note in target['heads']:
            if ' 또는 ' in note['conventional'] and not note['grace_to']:
                wanted = {NAMES[n] for n in note['conventional'].split(' 또는 ')}
                matches = [h for h in heads(candidate) if 8-h['source_step']==note['staff_step']
                           and Fraction(h['nominal_start'])==Fraction(note['nominal'])]
                if (len(matches)==1 and matches[0]['instrument'] in wanted
                        and any(applies(q,matches[0]) and wanted.issubset(q['choices']) for q in questions)):
                    note = dict(note,conventional=matches[0]['instrument'])
            adjusted.append(note)
        if compare_bar(candidate,dict(target,heads=adjusted))[1]=='exact':
            return True
    return False


def stats(score, ref, evaluation):
    row = s5.stats(score,ref,evaluation)
    row['local_flags'] = row['flags']
    row['question_correct'] = row['question_covered'] = 0
    ids = {q['id'] for q in score['questions']}
    row['silent_position_measures'] = []
    for bar, source in zip_longest(score['bars'],ref['play_order']):
        if not bar or any(r.get('question') not in ids for r in bar['review']):
            continue
        i = bar['source_measure']-1
        if (i<len(ref['measures']) and ref['measures'][i]['source_bar']==source
                and evaluation['written_states'][i][1]=='position/onset'):
            row['silent_position_measures'].append(i+1)
    by_bar = {}
    for q in score['questions']:
        for i in q.get('review_measures', []):
            by_bar.setdefault(i, []).append(q)
    if not by_bar:
        return row
    measures = measures_with_hand_directions(ref)
    for bar, source in zip_longest(score['bars'],ref['play_order']):
        if not bar or bar['source_measure'] not in by_bar or any(r.get('question') not in ids for r in bar['review']):
            continue
        i = bar['source_measure']-1
        if i>=len(measures) or measures[i]['source_bar']!=source:
            continue
        row['flags'] += 1
        cause = evaluation['written_states'][i][1]
        if cause=='exact':
            row['correct_flag'] += 1
            row['question_correct'] += 1
        elif cause in ('instrument','ambiguous instrument') and question_covers(bar,measures[i],by_bar[i+1]):
            row['silent'] -= 1
            row['silent_causes'][cause] -= 1
            row['question_covered'] += 1
    return row


def run(task):
    return s5.s4.run(task, output=OUT, statistics=stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tag", choices=["after", "before", "trial", "confirm", "real"])
    parser.add_argument("--commit")
    parser.add_argument("--keys", nargs="+")
    parser.add_argument("--levels", nargs="+", choices=s5.s4.prior.LEVELS, default=list(s5.s4.prior.LEVELS))
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.tag == "confirm":
        s5.s4.OUT = OUT
        s5.s4.confirm(args.commit, "ms3-holdout16", run)
    elif args.tag == "real":
        s5.s4.OUT = OUT
        s5.s4.real()
        score = s5.load(OUT/'real.json')
        ref = s5.load(s5.s4.s3.ROOT/'talkfile-ref-v2/geudae.reference.json')
        result = s5.load(OUT/'real-result.json')
        result.update(stats(score,ref,s5.s4.prior.evaluate(score,ref)))
        s5.write(OUT/'real-result.json',result)
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            for result in pool.map(run, development(args.tag, args.keys, args.levels)):
                print(result, flush=True)
