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
from bisect import bisect_left, bisect_right

import numpy as np

from backend.app.practice.bar_timing import bar_timing

FAMILIES = {
    'kick': 'kick',
    'snare': 'snare', 'side_stick': 'snare',
    'closed_hat': 'hat', 'open_hat': 'hat', 'pedal_hat': 'hat',
    'high_tom': 'tom', 'mid_tom': 'tom', 'floor_tom': 'tom',
    'crash': 'cymbal', 'ride': 'cymbal',
    'china': 'cymbal', 'splash': 'cymbal', 'ride_bell': 'cymbal',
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


def _local_beat(matched_ticks, matched_times, first_measure, last_measure, sixteenth, fallback, boundary):
    """Per-measure (intercept, slope) lines; measures without evidence borrow a neighbour."""
    ticks = np.asarray(matched_ticks, dtype=float)
    times = np.asarray(matched_times, dtype=float)
    lines = {}
    for measure in range(first_measure, last_measure + 1):
        inside = (ticks >= boundary(measure - 1)) & (ticks < boundary(measure + 2))
        if inside.sum() < 6 or np.ptp(ticks[inside]) < .75 * (boundary(measure + 1) - boundary(measure)):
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
            start_bar=None, end_bar=None, start_seconds=None, start_bpm=None, bars=None):
    """Grade a performance (transcribed onsets) against score notes on a 16th grid."""
    bpm = float(bpm)
    if not math.isfinite(bpm) or bpm <= 0:
        raise ValueError('Score tempo is not valid')
    score_sixteenth = 15.0 / bpm
    variable_tempo = False

    if bars:
        written, seconds, _, bar_bpms = bar_timing({'bpm': bpm, 'bars': bars})
        variable_tempo = bool(np.any(bar_bpms != bar_bpms[0]))
        # Keep the original arithmetic for single-tempo charts. Otherwise each
        # work tick represents the same amount of written playing time.
        working = written if np.all(bar_bpms == bpm) else seconds / score_sixteenth

        def boundary(bar):
            if bar < 0:
                return bar * working[1]
            if bar > len(bars):
                return working[-1] + (bar - len(bars)) * (working[-1] - working[-2])
            return working[bar]

        def measure_at(tick):
            return min(max(bisect_right(working, tick) - 1, 0), len(bars) - 1)

        def to_work(tick):
            if working is written:
                return tick
            i = min(max(bisect_right(written, tick) - 1, 0), len(bars) - 1)
            return working[i] + (tick - written[i]) * bpm / bar_bpms[i]

        def to_written(tick):
            if working is written:
                return tick
            i = measure_at(tick)
            return written[i] + (tick - working[i]) * bar_bpms[i] / bpm
    else:
        def boundary(bar):
            return 16 * bar

        def measure_at(tick):
            return math.floor(tick / 16)

        def to_work(tick):
            return tick

        def to_written(tick):
            return tick

    notes = sorted(({'grid_tick': int(e['grid_tick']) + (e.get('subtick') or 0)/2, 'instrument': e['instrument'],
                     'family': FAMILIES[e['instrument']]}
                    for e in score_events if e.get('instrument') in FAMILIES and e.get('grid_tick') is not None),
                   key=lambda n: (n['grid_tick'], FAMILY_ORDER.index(n['family']), n['instrument']))
    played = sorted(({'time': float(e['onset']), 'instrument': e['instrument'], 'family': FAMILIES[e['instrument']]}
                     for e in performance_events if e.get('instrument') in FAMILIES),
                    key=lambda p: p['time'])
    ranged = start_bar is not None or end_bar is not None or start_seconds is not None
    first_measure = (start_bar or 1) - 1
    last_measure = end_bar - 1 if end_bar is not None else (
        len(bars) - 1 if bars else measure_at(notes[-1]['grid_tick']) if notes else 0)
    start_tick, end_tick = boundary(first_measure), boundary(last_measure + 1)
    start_length = boundary(first_measure + 1) - start_tick
    selected = [n for n in notes if start_tick <= to_work(n['grid_tick']) < end_tick] if ranged else notes
    alignment_notes = selected if start_seconds is not None else notes
    if len(selected) < MIN_MATCHED or len(played) < MIN_MATCHED:
        raise ValueError(TOO_FEW)

    groups, families_at = {}, {}
    for note in alignment_notes:
        key = (to_work(note['grid_tick']), note['family'])
        groups[key] = groups.get(key, 0) + 1
        families_at.setdefault(key[0], set()).add(note['family'])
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

    def played_tick_length(tick, slope):
        # A working tick spans a fixed amount of written time. The spacing
        # between adjacent written sixteenths varies with the chart tempo.
        return slope * (bpm / bar_bpms[measure_at(tick)]) if bars else slope

    # 1. Global line.
    written_start_bpm = bar_bpms[first_measure] if bars else bpm
    search_sixteenth = score_sixteenth if start_bpm is None else score_sixteenth * written_start_bpm / start_bpm
    sixteenth, offset = _global_line(score_arrays, performance_arrays, search_sixteenth,
                                    hint=start_seconds, hint_radius=start_length, anchor_tick=start_tick)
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
        found = _assign(groups, lambda t: predicted[t], performance_by_family,
                        lambda t: 0.5 * played_tick_length(t, sixteenth))
        return sum(len(v) for v in found.values()), found

    # 2. A repeating groove fits the line at several score positions, so whole
    # measure shifts are each followed through and judged by what they explain.
    # Near-ties (a partial take of a repeating groove) go to the earliest score
    # position, because players start at the top.
    candidates = []
    base_bar = measure_at((played[0]['time'] - offset) / sixteenth)

    def shift_by(count):
        return boundary(base_bar) - boundary(base_bar - count)

    shifts = range(-8, 9)
    if ranged and start_seconds is None:
        # A recurring phrase can put the global peak far from the chosen
        # section. Also test shifts around its first bar against the full score.
        centre = base_bar - first_measure
        if not bars:
            centre = round((played[0]['time'] - offset - start_tick * sixteenth) / (16 * sixteenth))
        shifts = sorted(set(shifts) | set(range(centre - 8, centre + 9)))
    for shift in sorted({shift_by(shift) for shift in shifts}):
        candidate_offset = offset + shift * sixteenth
        distance = 0 if start_seconds is None else abs(candidate_offset + start_tick * sixteenth - start_seconds)
        if distance > start_length * sixteenth:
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
    offset += shift * sixteenth

    # 3. Local beat per measure, then rematch against it (twice).
    fit_first, fit_last = measure_at(ticks[0]), measure_at(ticks[-1])
    if not ranged and not bars:
        first_measure, last_measure = fit_first, fit_last
    lines, line_for = {}, None

    def expected(tick):
        intercept, slope = line_for(measure_at(tick))
        return intercept + slope * tick

    def local_sixteenth(tick):
        return played_tick_length(tick, line_for(measure_at(tick))[1])

    # Measures the follower lost borrow the nearest fitted line, so every pass
    # can win back roughly one more measure; stop once nothing more is gained.
    total = -1
    for iteration in range(16):
        if len(matched) < MIN_MATCHED:
            raise ValueError(TOO_FEW)
        lines, line_for = _local_beat([k[0] for k in matched], [time_of(k, v) for k, v in matched.items()],
                                      fit_first, fit_last, sixteenth, (offset, sixteenth), boundary)
        matched = _assign(groups, expected, performance_by_family, lambda t: 0.5 * local_sixteenth(t))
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
    measure_tolerances = {}
    if variable_tempo and tolerance_ms is None:
        measure_tolerances = {m: default_tolerance_ms(local_sixteenth(boundary(m)))
                              for m in range(first_measure, last_measure + 1)}

    # Grade score notes.  Several score notes of one family on one tick form a
    # group: each takes its own onset when there is one, else shares the first.
    taken, used = {}, set()
    graded = []
    for note in selected:
        key = (to_work(note['grid_tick']), note['family'])
        indices = matched.get(key, [])
        position = taken.get(key, 0)
        taken[key] = position + 1
        entry = dict(note, status='missed', offset_ms=None, time=None)
        if indices:
            index = indices[min(position, len(indices) - 1)]
            used.add((note['family'], index))
            time = performance_by_family[note['family']][index]
            deviation = (time - expected(key[0])) * 1000.0
            limit = measure_tolerances.get(measure_at(key[0]), tolerance)
            entry.update(status='ok' if abs(deviation) <= limit else ('early' if deviation < 0 else 'late'),
                         offset_ms=_round(deviation), time=_round(time, 4))
        graded.append(entry)

    # Extras on the score grid (inverse of the local beat).
    measures = list(range(first_measure, last_measure + 1))
    starts = [line_for(m)[0] + line_for(m)[1] * boundary(m) for m in measures]
    extra_start = starts[0] - (2 * bpm / written_start_bpm) * line_for(first_measure)[1]
    extra_end = line_for(last_measure)[0] + end_tick * line_for(last_measure)[1]
    extras = []
    for family, times in performance_by_family.items():
        for index, time in enumerate(times):
            if (family, index) in used or (ranged and not extra_start <= time < extra_end):
                continue
            measure = measures[max(0, min(len(measures) - 1, bisect_left(starts, time + 1e-9) - 1))]
            intercept, slope = line_for(measure)
            extras.append({'time': _round(time, 4), 'instrument': played[performance_index[family][index]]['instrument'],
                           'family': family, 'tick': _round(to_written((time - intercept) / slope), 2)})
    extras.sort(key=lambda e: e['time'])

    def tally(items):
        counts = {s: sum(1 for n in items if n['status'] == s) for s in ('ok', 'early', 'late', 'missed')}
        return counts, [n['offset_ms'] for n in items if n['offset_ms'] is not None]

    measure_rows, local = [], []
    for measure in measures:
        counts, offsets = tally([n for n in graded if measure_at(to_work(n['grid_tick'])) == measure])
        has_beat = measure in lines and bool(offsets)
        nominal = bar_bpms[measure] if bars else bpm
        actual = _round(15.0 / lines[measure][1] * (nominal / bpm), 2) if has_beat else None
        measure_rows.append({'index': measure, 'bpm': actual,
                             'mean_offset_ms': _round(np.mean(offsets)) if offsets else None, **counts,
                             'extra': sum(1 for e in extras if measure_at(to_work(e['tick'])) == measure)})
        if actual is not None:
            local.append(actual / nominal if bars else actual)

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
        result['boundary_times'] = [float(expected(to_work(tick))) for tick in boundary_ticks]
    return result
