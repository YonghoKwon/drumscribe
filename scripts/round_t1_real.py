"""Compare clock-aligned scores with raw drum detections. Shift is added to predictions."""

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from itertools import accumulate, chain
import json
import math
from pathlib import Path

FAMILIES = {
    'kick': 'kick',
    'snare': 'snare',
    'side_stick': 'snare',
    **dict.fromkeys(('closed_hat', 'open_hat', 'pedal_hat'), 'hat'),
    **dict.fromkeys(('high_tom', 'mid_tom', 'floor_tom'), 'tom'),
    **dict.fromkeys(('ride', 'ride_bell', 'crash', 'china', 'splash'), 'cymbal'),
}
# Integer nanoseconds keep both ends of the 50 ms tolerance inclusive.
UNIT = 10**9
TOL = 50_000_000
LIMIT = 80_000_000


def pairs(ref, pred, shift=0):
    """Maximum cardinality matching of two sorted onset lists (time, index)."""
    i = j = 0
    while i < len(ref) and j < len(pred):
        delta = pred[j][0] + shift - ref[i][0]
        if delta < -TOL:
            j += 1
        elif delta > TOL:
            i += 1
        else:
            yield ref[i][1], pred[j][1]
            i += 1
            j += 1


def buckets(rows, key):
    result = defaultdict(list)
    for i, (t, name) in enumerate(rows):
        label = key(name)
        if label is not None:
            result[label].append((t, i))
    for values in result.values():
        values.sort()
    return result


def optimum(ref, pred):
    """Sweep exact match-interval endpoints in independent time components."""
    changes = Counter()
    for name, refs in ref.items():
        timeline = sorted(
            [(t, 0, i) for t, i in refs] + [(t, 1, i) for t, i in pred.get(name, [])]
        )
        a, b = [], []

        def component():
            if not a or not b:
                return
            ends = {-LIMIT}
            times = [t for t, _ in b]
            for r, _ in a:
                for p in times[
                    bisect_left(times, r - LIMIT - TOL) : bisect_right(
                        times, r + LIMIT + TOL
                    )
                ]:
                    ends.update(
                        (max(-LIMIT, r - p - TOL), min(LIMIT + 1, r - p + TOL + 1))
                    )
            previous = 0
            for x in sorted(ends):
                count = sum(1 for _ in pairs(a, b, x))
                changes[x] += count - previous
                previous = count

        last = timeline[0][0]
        for t, side, i in timeline:
            if t - last > LIMIT + TOL:
                component()
                a, b = [], []
            (b if side else a).append((t, i))
            last = t
        component()
    points = sorted({-LIMIT, LIMIT + 1, *changes})
    count = 0
    best = (-1, 0, 0)
    for left, right in zip(points, points[1:]):
        count += changes[left]
        x = max(left, min(0, right - 1))
        best = max(best, (count, -abs(x), x))
    return best[2]


def counts(tp, ref, pred):
    return dict(
        tp=tp,
        fp=pred - tp,
        fn=ref - tp,
        f1=2 * tp / (ref + pred) if ref + pred else None,
        recall=tp / ref if ref else None,
    )


def evaluate(ref, pred, intro=(), *, align=True):
    """Rows are (integer nanoseconds, instrument). Intro contains reference indices."""
    intro = set(intro)
    grouped = [buckets(rows, FAMILIES.get) for rows in (ref, pred)]
    shift = optimum(*grouped) if align else 0
    result = {'shift_ms': shift / 1e6}
    matched = []
    for level, (a, b) in [
        ('group', grouped),
        ('detail', [buckets(rows, str) for rows in (ref, pred)]),
    ]:
        stats = {}
        labels = a.keys() | b.keys()
        labels.update(FAMILIES.values() if level == 'group' else FAMILIES)
        for name in sorted(labels):
            hits = list(pairs(a[name], b[name], shift))
            if level == 'group':
                matched.extend(hits)
            stats[name] = counts(len(hits), len(a[name]), len(b[name]))
        result[level] = stats
    result['micro'] = combine(result['group'].values())
    result['intro'] = dict(tp=sum(i in intro for i, _ in matched), ref=len(intro))
    # Attribute exact instruments first, then within-family substitutions,
    # then other coincident hits. Keep missed and extra notes in the matrix.
    used_r, used_p = set(), set()
    confusion = Counter()
    for key in [str, FAMILIES.get, lambda _: 'all']:
        a, b = [buckets(rows, key) for rows in (ref, pred)]
        for name in a.keys() & b.keys():
            for i, j in pairs(
                [v for v in a[name] if v[1] not in used_r],
                [v for v in b[name] if v[1] not in used_p],
                shift,
            ):
                confusion[(ref[i][1], pred[j][1])] += 1
                used_r.add(i)
                used_p.add(j)
    for i, (_, name) in enumerate(ref):
        if i not in used_r:
            confusion[(name, '<miss>')] += 1
    for j, (_, name) in enumerate(pred):
        if j not in used_p:
            confusion[('<extra>', name)] += 1
    result['confusion'] = matrix(confusion)
    return result


def matrix(counter):
    out = defaultdict(dict)
    for (a, b), value in sorted(counter.items()):
        out[a][b] = value
    return dict(out)


def combine(values):
    total = Counter()
    for item in values:
        total.update({k: item[k] for k in ('tp', 'fp', 'fn')})
    return counts(total['tp'], total['tp'] + total['fn'], total['tp'] + total['fp'])


def song(folder, label):
    def read(name):
        return json.loads((folder / name).read_bytes())

    clock, score = read('clock.json'), read('score.json')
    ticks, times = clock['ticks'], clock['times']
    if (
        len(times) != len(ticks)
        or len(times) < 2
        or any(
            not all(map(math.isfinite, seq))
            or any(b <= a for a, b in zip(seq, seq[1:]))
            for seq in (times, ticks)
        )
    ):
        raise ValueError(f'Invalid clock in {folder}')
    bars = list(accumulate((b['ticks'] for b in score['notation']['bars']), initial=0))
    notes = score['events']
    first = min((bisect_right(bars, e['grid_tick']) - 1 for e in notes), default=0)
    ref, intro = [], []
    for e in notes:
        tick = e['grid_tick']
        if not ticks[0] <= tick <= ticks[-1]:
            continue
        i = min(bisect_right(ticks, tick) - 1, len(ticks) - 2)
        t = times[i] + (times[i + 1] - times[i]) * (tick - ticks[i]) / (
            ticks[i + 1] - ticks[i]
        )
        if (
            first <= bisect_right(bars, tick) - 1 < first + 8
            and e['instrument'] in FAMILIES
        ):
            intro.append(len(ref))
        ref.append((round(t * UNIT), e['instrument']))
    pred = [
        (round(e['onset'] * UNIT), e['instrument'])
        for e in read(f'raw-{label}.json')['events']
        if times[0] <= e['onset'] <= times[-1]
    ]
    return evaluate(ref, pred, intro)


def aggregate(songs):
    out = {}
    for level in ('group', 'detail'):
        keys = set(chain.from_iterable(s[level] for s in songs))
        out[level] = {
            k: combine(s[level][k] for s in songs if k in s[level])
            for k in sorted(keys)
        }
    out['micro'] = combine(s['micro'] for s in songs)
    out['intro'] = {k: sum(s['intro'][k] for s in songs) for k in ('tp', 'ref')}
    confusion = Counter()
    for s in songs:
        for a, row in s['confusion'].items():
            confusion.update({(a, b): n for b, n in row.items()})
    out['confusion'] = matrix(confusion)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folders', nargs='+', type=Path)
    p.add_argument('--label', required=True)
    p.add_argument('--json', required=True, type=Path)
    args = p.parse_args()
    songs = {str(f): song(f, args.label) for f in args.folders}
    total = aggregate(list(songs.values()))
    print('song\tshift_ms\tgroup_F1\tintro_recall')
    for name, s in [*songs.items(), ('TOTAL', total)]:
        intro = s['intro']
        recall = intro.get('tp', 0) / intro['ref'] if intro.get('ref') else None
        s['intro']['recall'] = recall
        print(name, s.get('shift_ms', ''), s['micro']['f1'], recall, sep='\t')
    for level in ('group', 'detail'):
        print(f'\n{level}\tinstrument\tTP\tFP\tFN\tF1')
        for name, stats in total[level].items():
            print(
                'TOTAL', name, *(stats[k] for k in ('tp', 'fp', 'fn', 'f1')), sep='\t'
            )
    print('\nreference\tpredicted\tnotes')
    for actual, row in total['confusion'].items():
        for predicted, count in row.items():
            print(actual, predicted, count, sep='\t')
    args.json.write_text(
        json.dumps(
            dict(label=args.label, songs=songs, total=total),
            ensure_ascii=False,
            indent=2,
        ),
        encoding='utf8',
    )


if __name__ == '__main__':
    main()
