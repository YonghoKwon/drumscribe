"""Score placement on human playing: python scripts/round_b1_score_eval.py tune|check [--why].

Material is the dev2 recordings only (read only). Each score is the take's own
MIDI (velocity over 25) put on a 16th grid at the BPM in the file name. The 66
takes are split by sorted index: even = tune, odd = check.
"""
import argparse
import json
import re
import sys
import warnings
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings('ignore')
from backend.app.practice import score_take, tempo  # noqa: E402
from backend.app.practice.compare import FAMILIES  # noqa: E402
from scripts import round_b1_eval as material  # noqa: E402

CACHE = ROOT / 'var/qa/round-b1/score'
NAMES = {}
for instrument, family in FAMILIES.items():
    NAMES.setdefault(family, instrument)


def family(pitch):
    if pitch in (35, 36):
        return 'kick'
    if pitch in (37, 38, 40):
        return 'snare'
    if pitch in (22, 26, 42, 44, 46):
        return 'hat'
    return 'tom' if pitch in (41, 43, 45, 47, 48, 50, 58) else 'cymbal'


def label(path):
    return float(re.match(r'\d+_[^_]+_(\d+)_', path.name)[1])


def notes(midi):
    import pretty_midi
    return [(n.start, family(n.pitch), n.velocity) for i in pretty_midi.PrettyMIDI(str(midi)).instruments
            for n in i.notes]


def score_of(midi, bpm):
    step = 15 / bpm
    cells = {(round(t / step), f) for t, f, velocity in notes(midi) if velocity > 25}
    bars = int(max(t for t, _ in cells) // 16) + 1
    return {'events': [{'instrument': NAMES[f], 'grid_tick': t, 'subtick': 0} for t, f in sorted(cells)],
            'notation': {'bpm': bpm, 'measure_count': bars, 'time_signature': '4/4',
                         'bars': [{'ticks': 16, 'bpm': bpm}] * bars}}


def sections(path, midi):
    """[(name, first bar, offset in the recording, seconds of audio)]."""
    bpm = label(path)
    bars = score_of(midi, bpm)['notation']['measure_count']
    bar = 240 / bpm
    out = [('whole', 1, 0.0, None)]
    if bars >= 9:
        out.append(('middle', 5, 4 * bar - .05, min(bars, 20) * bar))
    return out


def take(path, offset, end):
    """(audio, rate, detected events) of one section; detection is kept on disk."""
    audio, rate = sf.read(path, dtype='float32', always_2d=True)
    audio = audio.mean(1)[int(offset * rate):int(end * rate) if end else None]
    saved = CACHE / f'{path.parent.parent.name}-{path.parent.name}-{path.stem}-{int(offset * 1000)}.json'
    if saved.exists():
        return audio, rate, json.loads(saved.read_text())
    events = tempo.detect(audio, rate)
    saved.write_text(json.dumps(events, default=lambda v: v.tolist()))
    return audio, rate, events


def judge(result, offset, bpm):
    """(verdict, extra numbers): ok, refused or WRONG."""
    placed = result['score']
    if placed['state'] != 'aligned':
        return 'refused', {}
    errors = [b['time'] + offset - (b['bar'] - 1) * 240 / bpm for b in placed['bars']]
    limit = max(.25, 30 / bpm)
    wrong = abs(np.median(errors)) >= .25 or np.mean(np.abs(errors) >= limit) > .1
    return ('WRONG' if wrong else 'ok'), {'missing': len(placed['missing']), 'extra': len(placed['extra']),
                                          'bars': len(placed['bars'])}


def why(score, events, offset, bpm):
    """What the correct placement looks like to the matcher."""
    chart = score_take.written(score)
    played = score_take._merged(events)
    times = np.array([row[0] + offset for row in played])
    inside = [i for i, t in enumerate(chart['times']) if times[0] - .08 <= t <= times[-1] + .08]
    found, mismatch, errors, used = 0, 0, [], set()
    for i in inside:
        j = int(np.argmin(np.abs(times - chart['times'][i])))
        if abs(times[j] - chart['times'][i]) <= .07:
            found += 1
            used.add(j)
            errors.append(abs(times[j] - chart['times'][i]))
            # Kick and snare only; a kick often sounds in the snare band too.
            want, got = chart['bands'][i], played[j][1]
            mismatch += ('kick' in want) != ('kick' in got) or (
                'kick' not in want and ('snare' in want) != ('snare' in got))
    strays = sum(j not in used and not row[2] for j, row in enumerate(played))
    return {'written': len(inside), 'heard': found, 'band_off': mismatch, 'played': len(played), 'stray': strays,
            'ms': [round(1000 * e, 1) for e in errors]}


def reason(score, events, offset):
    """What stopped an automatic placement, and whether the likeliest one was right."""
    chart = score_take.written(score)
    chart['times_list'] = chart['times'].tolist()
    taken = score_take._Take(chart, events)
    starts = [(i, 0) for i in range(len(chart['ticks']) - score_take.MIN_NOTES + 1)]
    found = score_take._place(chart, taken, starts, 1.0)
    if not found:
        return 'nothing to follow'
    best = found[0]
    paired = len(best['pairs'])
    error = np.median([taken.times[j] + offset - chart['times'][i] for i, j in best['pairs']])
    place = 'right place' if abs(error) < .25 else 'other place'
    failed = [name for name, bad in (
        ('notes not heard', paired / (paired + best['missed']) < score_take.MIN_HEARD),
        ('unwritten hits', best['stray'] / (paired + best['stray']) > score_take.MAX_STRAY),
        ('runs past the end', best['overrun'] > score_take.OVERRUN_BARS),
        ('kick/snare differ', not (best['kick'] / paired <= score_take.KICK_CLOSE and best['agreement'] >= -.1
                                   or best['kick'] / paired <= score_take.KICK_LOOSE
                                   and best['agreement'] >= score_take.AGREEMENT)),
        ('too short', paired < score_take.MIN_NOTES)) if bad]
    if not failed:
        rival = any(best['score'] - other['score'] < score_take.MARGIN
                    and not score_take._same_reading(best, other) for other in found[1:])
        failed = ['repeating bars' if rival else 'second opinion on bar lines']
    return f"{', '.join(failed)} ({place})"


def one(job):
    index, recordings, args = job
    path, midi = recordings[index]
    bpm = label(path)
    score = score_of(midi, bpm)
    rows = []
    for name, first, offset, end in sections(path, midi):
        audio, rate, events = take(path, offset, end)
        row = {'take': index, 'name': name, 'file': path.stem[:44]}
        for kind, start_bar in (('auto', None), ('given', first), ('shifted', first + 1)):
            if start_bar is not None and not args['start']:
                continue
            extra = {} if start_bar is None else {'start_bar': start_bar}
            result = score_take.analyze(audio, rate, events, score, target=bpm, **extra)
            if result['state'] != 'ok':
                row[kind] = ('unreadable', {})
                continue
            row[kind] = judge(result, offset, bpm)
        if args['why']:
            row['why'] = why(score, events, offset, bpm)
            if row['auto'][0] == 'refused':
                row['reason'] = reason(score, events, offset)
        rows.append(row)
    # Other songs at the same tempo must never be accepted.
    same = [k for k, (p, _) in enumerate(recordings) if k != index and label(p) == bpm]
    same.sort(key=lambda k: (k - index) % len(recordings))
    audio, rate, events = take(path, 0.0, None)
    for k in same[:3]:
        other = score_of(recordings[k][1], bpm)
        row = {'take': index, 'name': 'other', 'file': path.stem[:44], 'against': k}
        for kind, start_bar in (('auto', None), ('given', 1)):
            if start_bar is not None and not args['start']:
                continue
            extra = {} if start_bar is None else {'start_bar': start_bar}
            result = score_take.analyze(audio, rate, events, other, target=bpm, **extra)
            row[kind] = ('accepted' if (result.get('score') or {}).get('state') == 'aligned' else 'refused', {})
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('part', choices=['tune', 'check'])
    parser.add_argument('--why', action='store_true', help='counts behind the refusals')
    parser.add_argument('--no-start', action='store_true', help='skip the given start bar (the code before it)')
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    recordings = material.recordings('dev2', material.FRESH)
    indices = range(0 if args.part == 'tune' else 1, len(recordings), 2)
    options = {'why': args.why, 'start': not args.no_start}
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = [row for group in pool.map(one, [(i, recordings, options) for i in indices]) for row in group]
    (CACHE / f'{args.part}-rows.json').write_text(json.dumps(rows))
    report(args, rows, len(indices))


def report(args, rows, takes):
    print(f'{args.part}: {takes} takes')
    for name in ('whole', 'middle'):
        part = [r for r in rows if r['name'] == name]
        for kind in ('auto', 'given', 'shifted'):
            have = [r[kind] for r in part if kind in r]
            if not have:
                continue
            count = {v: sum(h[0] == v for h in have) for v in ('ok', 'refused', 'unreadable', 'WRONG')}
            flags = [h[1] for h in have if h[0] == 'ok']
            noise = ''
            if flags:
                noise = (f" | per aligned take: missing {np.mean([f['missing'] for f in flags]):.2f},"
                         f" extra {np.mean([f['extra'] for f in flags]):.2f} bars"
                         f" (of {np.mean([f['bars'] for f in flags]):.0f})")
            print(f"  {name:6} {kind:7} ok {count['ok']}/{len(have)} refused {count['refused']}"
                  f" unreadable {count['unreadable']} WRONG {count['WRONG']}{noise}")
    other = [r for r in rows if r['name'] == 'other']
    for kind in ('auto', 'given'):
        have = [r for r in other if kind in r]
        if have:
            bad = [(r['take'], r['against']) for r in have if r[kind][0] == 'accepted']
            print(f'  other  {kind:7} accepted {len(bad)}/{len(have)} {bad}')
    if args.why:
        part = [r for r in rows if 'why' in r]
        reasons = Counter((r['name'], r['reason']) for r in part if 'reason' in r)
        for (name, text), number in sorted(reasons.items()):
            print(f'  refused {name}: {text}: {number}')
        for name, subset in (('refused', [r for r in part if r['auto'][0] != 'ok']),
                             ('aligned', [r for r in part if r['auto'][0] == 'ok'])):
            if not subset:
                continue
            total = {k: sum(r['why'][k] for r in subset) for k in ('written', 'heard', 'band_off', 'played', 'stray')}
            ms = [e for r in subset for e in r['why']['ms']]
            print(f"  why, {name} sections {len(subset)}: written {total['written']} heard {total['heard']}"
                  f" ({total['heard'] / total['written']:.1%}), band disagreements {total['band_off']}"
                  f" ({total['band_off'] / max(total['heard'], 1):.1%} of heard), played {total['played']}"
                  f" not written {total['stray']} ({total['stray'] / total['played']:.1%}),"
                  f" timing p50/p95 {np.median(ms):.1f}/{np.percentile(ms, 95):.1f} ms")
            print('    under 85% heard:', sum(r['why']['heard'] < .85 * r['why']['written'] for r in subset),
                  '| under 85% of played written:',
                  sum(r['why']['stray'] > .15 * r['why']['played'] for r in subset),
                  '| over 20% band disagreement:',
                  sum(r['why']['band_off'] > .2 * max(r['why']['heard'], 1) for r in subset))


if __name__ == '__main__':
    main()
