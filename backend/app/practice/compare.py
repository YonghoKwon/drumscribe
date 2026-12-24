"""Align a transcribed performance to a score and grade every score note.

The player has no metronome, so the mapping from score ticks (16th notes) to
performance seconds is unknown.  It is found in three steps:

1. a family-aware Hough vote over (played tempo, offset) for the global line,
2. a phase-locked follower that walks outwards from the best-explained part of
   the score so that gradual tempo drift is followed instead of punished,
3. a robust local line per measure (three-measure window) that is the "local
   beat" every note deviation is measured against.
"""
import math
from bisect import bisect_left

import numpy as np

FAMILIES = {
    'kick': 'kick',
    'snare': 'snare', 'side_stick': 'snare',
    'closed_hat': 'hat', 'open_hat': 'hat', 'pedal_hat': 'hat',
    'high_tom': 'tom', 'mid_tom': 'tom', 'floor_tom': 'tom',
    'crash': 'cymbal', 'ride': 'cymbal',
}
FAMILY_ORDER = ('kick', 'snare', 'hat', 'tom', 'cymbal')
MIN_MATCHED = 8
MIN_RATIO, MAX_RATIO = 0.6, 1.5
MAX_PAIRS = 250_000
TOO_FEW = 'Too few notes could be matched between the recording and the score'


def default_tolerance_ms(sixteenth_seconds):
    return min(40.0, 0.18 * sixteenth_seconds * 1000.0)


def _vote(pairs, sixteenth, bin_fraction, hint, hint_radius, anchor_tick):
    """Best offset for one tempo: the fullest pair of adjacent histogram bins."""
    width = sixteenth * bin_fraction
    offsets = np.concatenate([(p[:, None] - s[None, :] * sixteenth).ravel() for s, p in pairs])
    low = offsets.min()
    index = ((offsets - low) / width).astype(np.int64)
    counts = np.bincount(index, minlength=int(index.max()) + 2)
    joined = counts[:-1] + counts[1:]
    if hint is None:
        best = int(joined.argmax())
    else:
        anchor_times = low + (np.arange(len(joined)) + 1) * width + anchor_tick * sixteenth
        distances = np.abs(anchor_times - hint)
        valid = (distances <= hint_radius * sixteenth) & (joined > 0)
        if not valid.any():
            return -1, None
        near_best = np.flatnonzero(valid & (joined >= .99 * joined[valid].max()))
        best = int(near_best[distances[near_best].argmin()])
    return int(joined[best]), float(low + (best + 1) * width)


def _global_line(score_by_family, performance_by_family, score_sixteenth, *,
                 hint=None, hint_radius=16, anchor_tick=0):
    pairs = []
    for family in FAMILY_ORDER:
        s = score_by_family.get(family)
        p = performance_by_family.get(family)
        if s is None or p is None:
            continue
        step = math.ceil(len(s) * len(p) / MAX_PAIRS)
        pairs.append((s, p[::step] if step > 1 else p))
    if not pairs:
        raise ValueError(TOO_FEW)
    coarse = (-1, None, None)
    for ratio in np.arange(MIN_RATIO, MAX_RATIO + 1e-9, 0.004):
        count, offset = _vote(pairs, score_sixteenth / ratio, 0.25, hint, hint_radius, anchor_tick)
        if count > coarse[0]:
            coarse = (count, ratio, offset)
    if coarse[1] is None:
        raise ValueError(TOO_FEW)
    # Compare fine bins with each other, retaining the coarse fit if none survive.
    fine = (-1, coarse[1], coarse[2])
    for ratio in np.arange(coarse[1] - 0.006, coarse[1] + 0.006 + 1e-9, 0.0005):
        count, offset = _vote(pairs, score_sixteenth / ratio, 0.15, hint, hint_radius, anchor_tick)
        if offset is None:
            continue
        if count > fine[0] or (count == fine[0] and abs(ratio - coarse[1]) < abs(fine[1] - coarse[1])):
            fine = (count, ratio, offset)
    count, ratio, offset = fine
    return score_sixteenth / ratio, offset


def _nearest(times, value):
    """Index of the onset closest to value in a sorted list, or None."""
    if not times:
        return None
    position = bisect_left(times, value)
    candidates = [i for i in (position - 1, position) if 0 <= i < len(times)]
    return min(candidates, key=lambda i: abs(times[i] - value))


def _assign(groups, expected, performance_by_family, window):
    """1:1 nearest matching; returns {(tick, family): [performance index, ...]}."""
    candidates = []
    for (tick, family) in groups:
        times = performance_by_family.get(family, [])
        target, reach = expected(tick), window(tick)
        index = bisect_left(times, target - reach)
        while index < len(times) and times[index] <= target + reach:
            candidates.append((abs(times[index] - target), tick, family, index))
            index += 1
    candidates.sort()
    used, matched = set(), {}
    for _, tick, family, index in candidates:
        key = (tick, family)
        if (family, index) in used or len(matched.get(key, ())) >= groups[key]:
            continue
        used.add((family, index))
        matched.setdefault(key, []).append(index)
    return matched


def _follow(ticks, families_at, performance_by_family, start, tick0, time0, sixteenth, direction):
    """Phase-locked walk over distinct score ticks; returns {tick: predicted time}."""
    predicted = {}
    base = sixteenth
    reference_tick, reference_time = tick0, time0
    order = range(start, len(ticks)) if direction > 0 else range(start - 1, -1, -1)
    for position in order:
        tick = ticks[position]
        target = reference_time + (tick - reference_tick) * sixteenth
        errors = []
        for family in families_at[tick]:
            times = performance_by_family.get(family, [])
            index = _nearest(times, target)
            if index is not None and abs(times[index] - target) <= 0.45 * sixteenth:
                errors.append(times[index] - target)
        predicted[tick] = target
        reference_tick, reference_time = tick, target
        if errors:
            error = float(np.median(errors))
            reference_time = target + 0.3 * error
            sixteenth += direction * 0.012 * error
            sixteenth = min(max(sixteenth, base * 0.75), base * 1.35)
    return predicted


def _robust_line(ticks, times):
    """Line fit that ignores a minority of consistently displaced notes."""
    weights = np.ones(len(ticks))
    slope = intercept = 0.0
    for _ in range(6):
        total = weights.sum()
        if total < 3:
            return None
        mean_tick = (weights * ticks).sum() / total
        mean_time = (weights * times).sum() / total
        spread = (weights * (ticks - mean_tick) ** 2).sum()
        if spread <= 1e-9:
            return None
        slope = (weights * (ticks - mean_tick) * (times - mean_time)).sum() / spread
        intercept = mean_time - slope * mean_tick
        residual = times - (intercept + slope * ticks)
        centre = np.median(residual)
        scale = max(1.4826 * np.median(np.abs(residual - centre)) * 3.0, 0.012)
        ratio = (residual - centre) / scale
        weights = np.where(np.abs(ratio) < 1, (1 - ratio ** 2) ** 2, 0.0)
    return float(intercept), float(slope)


def _local_beat(matched_ticks, matched_times, first_measure, last_measure, sixteenth, fallback):
    """Per-measure (intercept, slope) lines; measures without evidence borrow a neighbour."""
    ticks = np.asarray(matched_ticks, dtype=float)
    times = np.asarray(matched_times, dtype=float)
    lines = {}
    for measure in range(first_measure, last_measure + 1):
        inside = (ticks >= 16 * (measure - 1)) & (ticks < 16 * (measure + 2))
        if inside.sum() < 6 or np.ptp(ticks[inside]) < 12:
            continue
        line = _robust_line(ticks[inside], times[inside])
        if line and 0.6 * sixteenth <= line[1] <= 1.6 * sixteenth:
            lines[measure] = line
    fitted = sorted(lines)
    cache = {}

    def line_for(measure):
        if measure in lines:
            return lines[measure]
        if not fitted:
            return fallback
        if measure not in cache:
            cache[measure] = lines[min(fitted, key=lambda other: abs(other - measure))]
        return cache[measure]

    return lines, line_for


def _round(value, digits=1):
    return None if value is None else round(float(value), digits)


def compare(score_events, bpm, performance_events, *, tolerance_ms=None, boundary_ticks=None,
            start_bar=None, end_bar=None, start_seconds=None, start_bpm=None):
    """Grade a performance (transcribed onsets) against score notes on a 16th grid."""
    bpm = float(bpm)
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError('Score tempo is not valid')
    score_sixteenth = 15.0 / bpm
    notes = sorted(({'grid_tick': int(e['grid_tick']) + (e.get('subtick') or 0)/2, 'instrument': e['instrument'],
                     'family': FAMILIES[e['instrument']]}
                    for e in score_events if e.get('instrument') in FAMILIES and e.get('grid_tick') is not None),
                   key=lambda n: (n['grid_tick'], FAMILY_ORDER.index(n['family']), n['instrument']))
    played = sorted(({'time': float(e['onset']), 'instrument': e['instrument'], 'family': FAMILIES[e['instrument']]}
                     for e in performance_events if e.get('instrument') in FAMILIES),
                    key=lambda p: p['time'])
    ranged = start_bar is not None or end_bar is not None or start_seconds is not None
    first_measure = (start_bar or 1) - 1
    last_measure = end_bar - 1 if end_bar is not None else math.floor(notes[-1]['grid_tick'] / 16) if notes else 0
    start_tick, end_tick = 16 * first_measure, 16 * (last_measure + 1)
    selected = [n for n in notes if start_tick <= n['grid_tick'] < end_tick] if ranged else notes
    alignment_notes = selected if start_seconds is not None else notes
    if len(selected) < MIN_MATCHED or len(played) < MIN_MATCHED:
        raise ValueError(TOO_FEW)

    groups, families_at = {}, {}
    for note in alignment_notes:
        key = (note['grid_tick'], note['family'])
        groups[key] = groups.get(key, 0) + 1
        families_at.setdefault(note['grid_tick'], set()).add(note['family'])
    performance_by_family, performance_index = {}, {}
    for position, onset in enumerate(played):
        performance_by_family.setdefault(onset['family'], []).append(onset['time'])
        performance_index.setdefault(onset['family'], []).append(position)
    score_arrays = {}
    for (tick, family) in groups:
        score_arrays.setdefault(family, []).append(tick)
    score_arrays = {f: np.asarray(sorted(v), dtype=float) for f, v in score_arrays.items()}
    performance_arrays = {f: np.asarray(v, dtype=float) for f, v in performance_by_family.items()}

    def time_of(key, indices):
        return performance_by_family[key[1]][indices[0]]

    # 1. Global line.
    sixteenth, offset = _global_line(score_arrays, performance_arrays,
                                    15 / start_bpm if start_bpm is not None else score_sixteenth,
                                    hint=start_seconds, anchor_tick=start_tick)
    ticks = sorted(families_at)

    def track(offset, sixteenth):
        """Follow drift outwards from the middle of the region the line explains."""
        first = _assign(groups, lambda t: offset + t * sixteenth, performance_by_family, lambda t: 0.3 * sixteenth)
        if len(first) < MIN_MATCHED:
            return 0, None
        anchor_ticks = np.asarray([k[0] for k in first], dtype=float)
        if np.ptp(anchor_ticks) >= 8:
            slope, intercept = np.polyfit(anchor_ticks, np.asarray([time_of(k, v) for k, v in first.items()]), 1)
            if 0.9 * sixteenth <= slope <= 1.1 * sixteenth:
                sixteenth, offset = float(slope), float(intercept)
        anchor = float(np.median(anchor_ticks))
        start = min(range(len(ticks)), key=lambda i: abs(ticks[i] - anchor))
        origin = (ticks[start], offset + ticks[start] * sixteenth, sixteenth)
        predicted = _follow(ticks, families_at, performance_by_family, start, *origin, 1)
        predicted.update(_follow(ticks, families_at, performance_by_family, start, *origin, -1))
        found = _assign(groups, lambda t: predicted[t], performance_by_family, lambda t: 0.5 * sixteenth)
        return sum(len(v) for v in found.values()), found

    # 2. A repeating groove fits the line at several score positions, so whole
    # measure shifts are each followed through and judged by what they explain.
    # Near-ties (a partial take of a repeating groove) go to the earliest score
    # position, because players start at the top.
    candidates = []
    shifts = range(-8, 9)
    if ranged and start_seconds is None:
        # A recurring phrase can put the global peak far from the chosen
        # section. Also test shifts around its first bar against the full score.
        centre = round((played[0]['time'] - offset - start_tick * sixteenth) / (16 * sixteenth))
        shifts = sorted(set(shifts) | set(range(centre - 8, centre + 9)))
    for shift in shifts:
        candidate_offset = offset + shift * 16 * sixteenth
        distance = 0 if start_seconds is None else abs(candidate_offset + start_tick * sixteenth - start_seconds)
        if distance > 16 * sixteenth:
            continue
        count, found = track(candidate_offset, sixteenth)
        if found:
            in_range = sum(len(v) for k, v in found.items() if start_tick <= k[0] < end_tick) if ranged else 0
            candidates.append((count, -distance, in_range, shift, found))
    if not candidates:
        raise ValueError(TOO_FEW)
    most = max(c[0] for c in candidates)
    # A few prep hits can make the wrong occurrence look slightly fuller.
    comparable = (0.95 if start_seconds is not None else 0.99) * most
    _, _, _, shift, matched = max((c for c in candidates if c[0] >= comparable), key=lambda c: c[1:4])
    offset += shift * 16 * sixteenth

    # 3. Local beat per measure, then rematch against it (twice).
    fit_first, fit_last = math.floor(ticks[0] / 16), math.floor(ticks[-1] / 16)
    if not ranged:
        first_measure, last_measure = fit_first, fit_last
    lines, line_for = {}, None

    def expected(tick):
        intercept, slope = line_for(tick // 16)
        return intercept + slope * tick

    # Measures the follower lost borrow the nearest fitted line, so every pass
    # can win back roughly one more measure; stop once nothing more is gained.
    total = -1
    for iteration in range(16):
        if len(matched) < MIN_MATCHED:
            raise ValueError(TOO_FEW)
        lines, line_for = _local_beat([k[0] for k in matched], [time_of(k, v) for k, v in matched.items()],
                                      fit_first, fit_last, sixteenth, (offset, sixteenth))
        matched = _assign(groups, expected, performance_by_family, lambda t: 0.5 * line_for(t // 16)[1])
        gained = sum(len(v) for v in matched.values())
        if iteration and gained <= total:
            break
        total = gained
    if sum(len(v) for k, v in matched.items()
           if not ranged or start_tick <= k[0] < end_tick) < MIN_MATCHED:
        raise ValueError(TOO_FEW)

    matched_ticks = np.asarray([k[0] for k in matched], dtype=float)
    matched_times = np.asarray([time_of(k, v) for k, v in matched.items()])
    if np.ptp(matched_ticks) >= 8:
        slope, intercept = np.polyfit(matched_ticks, matched_times, 1)
        played_sixteenth, played_offset = float(slope), float(intercept)
    else:
        played_sixteenth, played_offset = sixteenth, offset
    tolerance = float(tolerance_ms) if tolerance_ms is not None else default_tolerance_ms(played_sixteenth)

    # Grade score notes.  Several score notes of one family on one tick form a
    # group: each takes its own onset when there is one, else shares the first.
    taken, used = {}, set()
    graded = []
    for note in selected:
        key = (note['grid_tick'], note['family'])
        indices = matched.get(key, [])
        position = taken.get(key, 0)
        taken[key] = position + 1
        entry = dict(note, status='missed', offset_ms=None, time=None)
        if indices:
            index = indices[min(position, len(indices) - 1)]
            used.add((note['family'], index))
            time = performance_by_family[note['family']][index]
            deviation = (time - expected(note['grid_tick'])) * 1000.0
            entry.update(status='ok' if abs(deviation) <= tolerance else ('early' if deviation < 0 else 'late'),
                         offset_ms=_round(deviation), time=_round(time, 4))
        graded.append(entry)

    # Extras on the score grid (inverse of the local beat).
    measures = list(range(first_measure, last_measure + 1))
    starts = [line_for(m)[0] + line_for(m)[1] * 16 * m for m in measures]
    extra_start = starts[0] - 2 * line_for(first_measure)[1]
    extra_end = line_for(last_measure)[0] + end_tick * line_for(last_measure)[1]
    extras = []
    for family, times in performance_by_family.items():
        for index, time in enumerate(times):
            if (family, index) in used or (ranged and not extra_start <= time < extra_end):
                continue
            measure = measures[max(0, min(len(measures) - 1, bisect_left(starts, time + 1e-9) - 1))]
            intercept, slope = line_for(measure)
            extras.append({'time': _round(time, 4), 'instrument': played[performance_index[family][index]]['instrument'],
                           'family': family, 'tick': _round((time - intercept) / slope, 2)})
    extras.sort(key=lambda e: e['time'])

    def tally(items):
        counts = {s: sum(1 for n in items if n['status'] == s) for s in ('ok', 'early', 'late', 'missed')}
        return counts, [n['offset_ms'] for n in items if n['offset_ms'] is not None]

    measure_rows = []
    for measure in measures:
        counts, offsets = tally([n for n in graded if n['grid_tick'] // 16 == measure])
        has_beat = measure in lines and bool(offsets)
        measure_rows.append({'index': measure, 'bpm': _round(15.0 / lines[measure][1], 2) if has_beat else None,
                             'mean_offset_ms': _round(np.mean(offsets)) if offsets else None, **counts,
                             'extra': sum(1 for e in extras if math.floor(e['tick'] / 16) == measure)})

    local = [row['bpm'] for row in measure_rows if row['bpm'] is not None]
    drift = None
    if len(local) >= 3:
        third = max(1, len(local) // 3)
        drift = _round((np.mean(local[-third:]) / np.mean(local[:third]) - 1) * 100.0, 2)
    counts, offsets = tally(graded)
    by_family = {}
    for family in FAMILY_ORDER:
        members = [n for n in graded if n['family'] == family]
        if members:
            family_counts, family_offsets = tally(members)
            by_family[family] = {'notes': len(members), **family_counts,
                                 'bias_ms': _round(np.mean(family_offsets)) if family_offsets else None}
    covered = [n['grid_tick'] for n in graded if n['status'] != 'missed']
    played_bpm = 15.0 / played_sixteenth
    result = {
        'score_bpm': _round(bpm, 3), 'played_bpm': _round(played_bpm, 3), 'tempo_ratio': _round(played_bpm / bpm, 4),
        'tolerance_ms': _round(tolerance), 'offset_seconds': _round(played_offset, 4),
        'coverage': {'first_tick': min(covered), 'last_tick': max(covered)},
        'notes': graded, 'extras': extras, 'measures': measure_rows,
        'summary': {'notes': len(graded), **counts, 'extra': len(extras),
                    'accuracy': _round(counts['ok'] / len(graded), 4),
                    'mean_abs_offset_ms': _round(np.mean(np.abs(offsets))) if offsets else None,
                    'bias_ms': _round(np.mean(offsets)) if offsets else None,
                    'tempo_drift_percent': drift, 'by_family': by_family},
    }
    if boundary_ticks is not None:
        result['boundary_times'] = [float(expected(tick)) for tick in boundary_ticks]
    return result
