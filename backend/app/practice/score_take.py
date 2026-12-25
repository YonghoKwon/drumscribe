"""Find where a take sits in a chosen score, and grade tempo against its bars.

`file_alignment` fits the whole score. This matches the detected attacks (kick, snare
or cymbal) against the written notes, starting anywhere, on the written tempo
map. Positions are compared by likelihood, so a soft note that was not heard or
a snare heard as something else is weak evidence, not an error. A position is
reported only when no other explains the playing nearly as well (or the player
said which bar they started from); otherwise the take is analysed without it.
"""
import numpy as np

from backend.app.practice import tempo
from backend.app.practice.bar_timing import bar_timing
from backend.app.practice.compare import FAMILIES
from backend.app.practice.file_alignment import align

UNMATCHED = '악보와 맞추지 못해 박자만 분석했어요'
BANDS = ('kick', 'snare', 'cymbal')
BAND_OF = {'kick': 'kick', 'snare': 'snare', 'tom': 'snare', 'hat': 'cymbal', 'cymbal': 'cymbal'}
# How the detector hears human playing: how often a band shows up where it is
# written and where it is not (measured on the tune half of the recordings).
# Kick is reliable, snare is often lost, the cymbal band says little.
HEARD = {'kick': (.90, .08), 'snare': (.65, .12), 'cymbal': (.75, .43)}
HIT, HIT_CYMBAL = .95, .88  # a written attack is detected; soft hats less often
STRAY_COST = 1.0  # a played attack nothing is written for
MIN_NOTES = 16
MIN_HEARD = .75  # share of the written attacks that were detected
MAX_STRAY = .3  # share of the played attacks that nothing explains
# Band agreement is measured against what a correct placement would give.
KICK_CLOSE, KICK_LOOSE, AGREEMENT = .08, .25, .4
MARGIN = 10.0  # how much less likely the next position must be
ANCHORS = 12  # played attacks that may be the first one of the score section
PROBE = 24  # written attacks tried before a start position is followed through
SEGMENT = 24  # written attacks between checks that it is still in step
SHIFT_COST = 6.0
CHECKED = 60
FOLLOWED = 300
OVERRUN_BARS = 2.0


def written(score):
    """Distinct written attacks: tick, bands, seconds at the written tempo."""
    starts, seconds, lengths, bpms = bar_timing(score['notation'])
    notes = {}
    for event in score['events']:
        family = FAMILIES.get(event.get('instrument'))
        if not family or event.get('grid_tick') is None:
            continue
        tick = round(float(event['grid_tick']) + float(event.get('subtick') or 0) / 2, 3)
        if 0 <= tick < starts[-1]:
            notes.setdefault(tick, set()).add(BAND_OF[family])
    ticks = np.array(sorted(notes))
    return {'ticks': ticks, 'bands': [notes[t] for t in ticks], 'times': np.interp(ticks, starts, seconds),
            'starts': starts, 'seconds': seconds, 'bpms': bpms, 'lengths': lengths,
            'sixteenth': 15 / bpms[np.clip(np.searchsorted(starts, ticks, side='right') - 1, 0, len(bpms) - 1)]}


def _merged(onsets):
    """(time, bands, faint) per attack; a faint one need not be written."""
    levels = [o['level'] for o in onsets if o.get('level')]
    floor = .25 * float(np.median(levels)) if levels else 0
    result = []
    for onset in sorted(onsets, key=lambda o: o['time']):
        if result and onset['time'] - result[-1][0] < .03:
            result[-1][1].update(onset['bands'])
            result[-1][2] &= onset.get('level', floor) < floor
        else:
            result.append([float(onset['time']), set(onset['bands']), onset.get('level', floor) < floor])
    return result


class _Take:
    """The played attacks and what each would say about a written one."""

    def __init__(self, chart, onsets):
        played = _merged(onsets)
        self.times = [row[0] for row in played]
        self.bands = [row[1] for row in played]
        self.faint = [row[2] for row in played]
        span = max(self.times[-1] - self.times[0], 1.0) if played else 1.0
        # A detection lands near any given moment this often by chance.
        chance = float(np.clip(.12 * len(played) / span, .1, .9))
        self.hit = {p: (float(np.log(p / chance)), float(np.log((1 - p) / (1 - chance)))) for p in (HIT, HIT_CYMBAL)}
        share = {b: float(np.clip(np.mean([b in x for x in self.bands]) if played else .5, .05, .95)) for b in BANDS}
        self.shapes, means = {}, {}
        for key in {frozenset(b) for b in chart['bands']}:
            values = []
            for bands in self.bands:
                total = 0.0
                for b in BANDS:
                    p = HEARD[b][0 if b in key else 1]
                    total += np.log(p / share[b]) if b in bands else np.log((1 - p) / (1 - share[b]))
                values.append(float(total))
            self.shapes[key] = values
            # What the bands are worth on average where this shape was really played.
            means[key] = float(sum(q * np.log(q / share[b]) + (1 - q) * np.log((1 - q) / (1 - share[b]))
                                   for b in BANDS for q in [HEARD[b][0 if b in key else 1]]))
        self.evidence = [self.shapes[frozenset(b)] for b in chart['bands']]
        self.expected = [means[frozenset(b)] for b in chart['bands']]


def _follow(chart, take, start, stop, state, ratio):
    """Pair written attacks start..stop with played ones from `state` on."""
    T, wanted = chart['times_list'], chart['bands']
    times, bands, faint = take.times, take.bands, take.faint
    n, last = len(times), times[-1]
    at, anchor, k, r = state
    pairs, missed, stray, kick, hits, evidence, expected, over = [], 0, 0, 0, 0.0, 0.0, 0.0, False
    for s in range(start, stop):
        gap = T[s] - anchor
        predicted = at + gap * r
        tolerance = min(.08, max(.045, .5 * (T[s] - T[s - 1]) * r))
        if predicted > last + tolerance:
            over = True
            break
        hit = take.hit[HIT_CYMBAL if wanted[s] == {'cymbal'} else HIT]
        while k < n and times[k] < predicted - tolerance:
            stray += not faint[k]
            k += 1
        if k < n and times[k] <= predicted + tolerance:
            # The closest attack in reach, leaning to one that sounds as written.
            best, rank, m, heard = k, 1e9, k, take.evidence[s]
            while m < n and times[m] <= predicted + tolerance:
                value = abs(times[m] - predicted) / tolerance - .25 * heard[m]
                if value < rank:
                    best, rank = m, value
                m += 1
            stray += sum(not faint[x] for x in range(k, best))
            error = times[best] - predicted
            pairs.append((s, best))
            hits += hit[0]
            evidence += heard[best]
            expected += take.expected[s]
            kick += ('kick' in wanted[s]) != ('kick' in bands[best])
            # Follow the player, but drift back: dense hats could otherwise walk it off by a note.
            r += .06 * error / max(gap, .5) - .03 * (r - ratio)
            r = min(max(r, ratio * .85), ratio * 1.18)
            at, anchor, k = predicted + .5 * error, T[s], best + 1
        else:
            missed += 1
            hits += hit[1]
    return {'pairs': pairs, 'missed': missed, 'stray': stray, 'kick': int(kick), 'hits': hits,
            'evidence': evidence, 'expected': expected, 'over': over, 'state': (at, anchor, k, r)}


def _value(part):
    return part['hits'] + part['evidence'] - STRAY_COST * part['stray']


def _walk(chart, take, i, j, ratio, limit=None, resync=False):
    """Follow the score from written attack `i` at played attack `j`."""
    T, times = chart['times_list'], take.times
    first = take.hit[HIT_CYMBAL if chart['bands'][i] == {'cymbal'} else HIT]
    total = {'pairs': [(i, j)], 'missed': 0, 'stray': 0,
             'kick': int(('kick' in chart['bands'][i]) != ('kick' in take.bands[j])),
             'hits': first[0], 'evidence': take.evidence[i][j], 'expected': take.expected[i]}
    state = (times[j], T[i], j + 1, ratio)
    stop = len(T) if limit is None else min(len(T), i + limit)
    s = i + 1
    while s < stop:
        end = min(s + SEGMENT, stop)
        part = _follow(chart, take, s, end, state, ratio)
        if resync and (part['evidence'] < .6 * part['expected'] or len(part['pairs']) < .8 * (end - s)):
            # It may be following one note off: try again a little earlier and later.
            at, anchor, k, r = state
            unit = chart['sixteenth'][s] * r
            rank = _value(part)
            for shift in (-2, -1, 1, 2):
                moved = at + shift * unit
                back = k
                while back > state[2] - 4 and back > j + 1 and times[back - 1] > moved:
                    back -= 1
                other = _follow(chart, take, s, end, (moved, anchor, back, r), ratio)
                if _value(other) - SHIFT_COST > rank:
                    part, rank = other, _value(other) - SHIFT_COST
        for key in ('pairs', 'missed', 'stray', 'kick', 'hits', 'evidence', 'expected'):
            total[key] += part[key]
        state = part['state']
        if part['over']:
            break
        s = end
    total['overrun'] = 0.0
    if limit is None:
        total['stray'] += sum(not f for f in take.faint[state[2]:])
        if total['pairs'][-1][0] >= len(T) - 2:
            last = next((times[k] for k in range(len(times) - 1, -1, -1) if not take.faint[k]), 0)
            bar = 240 / chart['bpms'][-1] * state[3]
            total['overrun'] = (last - times[total['pairs'][-1][1]]) / bar
    total['agreement'] = total['evidence'] / max(total['expected'], 1e-9)
    total['score'] = _value(total)
    return total


def _anchors(take):
    """(played index, cost of what precedes it): a few counted hats are free."""
    result, hats, cost = [], 0, 0
    for j in range(min(ANCHORS, len(take.times))):
        result.append((j, cost))
        if take.faint[j]:
            continue
        if take.bands[j] <= {'cymbal'} and hats < 8:
            hats += 1
        else:
            cost += STRAY_COST
    return result


def _place(chart, take, starts, ratio):
    """Placements beginning at the written attacks `starts` [(index, cost)], best first."""
    anchors, probes, found = _anchors(take), [], []
    for i, lead in starts:
        here = []
        for j, skipped in anchors:
            if take.faint[j] or take.evidence[i][j] < -3:
                continue
            for factor in (.94, 1, 1.06):
                value = _walk(chart, take, i, j, ratio * factor, PROBE)['score'] - skipped
                here.append((value, -j, -abs(factor - 1), factor, skipped + lead))
        if here:
            value, j, _, factor, cost = max(here)
            probes.append((value - lead, i, -j, factor, cost))
    probes.sort(reverse=True)
    # Long scores: follow the likeliest openings, and always the score's own.
    for number, (opening, i, j, factor, cost) in enumerate(probes):
        if number >= FOLLOWED and i >= 4:
            continue
        walks = [(_walk(chart, take, i, j, ratio * f), ratio * f) for f in {factor, 1}]
        placed, pace = max(walks, key=lambda w: w[0]['score'])
        placed['score'] -= cost
        found.append((placed, i, j, pace, cost, opening))
    found.sort(key=lambda f: -f[0]['score'])
    # The likeliest are followed again, this time catching a slip to the next
    # note: the best so far, the best openings, and the score's first notes.
    openings = {f[1] for f in sorted(found, key=lambda f: -f[5])[:CHECKED // 2]}
    result = []
    for number, (placed, i, j, pace, cost, _) in enumerate(found):
        if number < CHECKED or i < 4 or i in openings:
            placed = _walk(chart, take, i, j, pace, resync=True)
            placed['score'] -= cost
        placed['skipped'] = j
        result.append(placed)
    result.sort(key=lambda f: -f['score'])
    return result


def _fits(placed):
    """Whether the playing is what the score says, wherever that is in it."""
    paired = len(placed['pairs'])
    # Playing on well past the last written note means it was placed too late.
    if placed['overrun'] > OVERRUN_BARS:
        return False
    if not (paired >= MIN_NOTES and paired / (paired + placed['missed']) >= MIN_HEARD
            and placed['stray'] / (paired + placed['stray']) <= MAX_STRAY):
        return False
    # Another song at the same tempo shares the hats; its kicks or snares do not.
    kick = placed['kick'] / paired
    return ((kick <= KICK_CLOSE and placed['agreement'] >= -.1)
            or (kick <= KICK_LOOSE and placed['agreement'] >= AGREEMENT))


def _same_reading(a, b):
    """Two placements that give the played attacks the same written places."""
    one, two = {j: i for i, j in a['pairs']}, {j: i for i, j in b['pairs']}
    shared = one.keys() & two.keys()
    if len(shared) < .5 * min(len(one), len(two)):
        return False
    return sum(one[j] == two[j] for j in shared) >= .8 * len(shared)


def _whole_score(chart, take, placed, ratio):
    """The take runs from the first written attack to the last: same length."""
    T, pairs = chart['times'], placed['pairs']
    if pairs[0][0] > 1 or pairs[-1][0] < len(T) - 3:
        return False
    beat = 60 / chart['bpms'][0] * ratio
    played = [t for t, faint in zip(take.times, take.faint) if not faint]
    return abs((played[-1] - take.times[pairs[0][1]]) - (T[-1] - T[pairs[0][0]]) * ratio) <= 2 * beat


def locate(score, onsets, played_ratio, start_bar=None):
    """The one convincing placement of the take in the score, or None.

    With `start_bar` (the player's own word) the score is followed from the first
    note written there or, in a bar of rest, after it,
    unless the playing does not fit it or clearly belongs somewhere else.
    """
    chart = written(score)
    chart['times_list'] = chart['times'].tolist()
    take = _Take(chart, onsets)
    count = len(chart['ticks'])
    if len(take.times) < MIN_NOTES or count < MIN_NOTES:
        return None
    found = _place(chart, take, [(i, 0) for i in range(count - MIN_NOTES + 1)], played_ratio)
    if start_bar is not None:
        if not 1 <= start_bar <= len(chart['lengths']):
            return None
        line = chart['starts'][start_bar - 1]
        first = int(np.searchsorted(chart['ticks'], line - 1e-6))
        # The first written attacks of the bar may have gone undetected.
        # A bar with nothing written in it hands over to the next one that has a note.
        beyond = chart['starts'][start_bar:]
        end = beyond[beyond > chart['ticks'][first] + 1e-6][0] if first < count else line
        near = [(i, 2 * STRAY_COST * (i - first)) for i in range(first, min(first + 3, count))
                if chart['ticks'][i] < min(end, chart['ticks'][first] + 5)]
        given = [f for f in _place(chart, take, near, played_ratio) if _fits(f)]
        if not given:
            return None
        best = given[0]
        if found and _fits(found[0]) and found[0]['score'] - best['score'] >= MARGIN \
                and not _same_reading(best, found[0]):
            return None
        return _bars(chart, best, take.times, take.faint)
    if not found or not _fits(found[0]):
        return None
    best = found[0]
    rivals = [f for f in found[1:] if best['score'] - f['score'] < MARGIN and not _same_reading(best, f)]
    if rivals:
        # Repeating bars read equally well elsewhere. Only a take as long as the
        # score, from its first note, is still known to start at bar 1.
        top = [f for f in [best, *rivals] if f['score'] >= best['score'] - 1
               and _whole_score(chart, take, f, played_ratio)]
        if not top:
            return None
        best = top[0]
    return _bars(chart, best, take.times, take.faint)


def _bars(chart, best, times, faint):
    ticks, T, starts = chart['ticks'], chart['times'], chart['starts']
    written_at = np.array([T[i] for i, _ in best['pairs']])
    played_at = np.array([times[j] for _, j in best['pairs']])
    ratio = (played_at[-1] - played_at[0]) / max(written_at[-1] - written_at[0], 1e-9)

    def when(seconds):
        if seconds < written_at[0]:
            return played_at[0] + (seconds - written_at[0]) * ratio
        if seconds > written_at[-1]:
            return played_at[-1] + (seconds - written_at[-1]) * ratio
        return float(np.interp(seconds, written_at, played_at))

    bar_of = np.searchsorted(starts, ticks + 1e-6, side='right') - 1
    first, last = int(bar_of[best['pairs'][0][0]]), int(bar_of[best['pairs'][-1][0]])
    boundaries = [when(chart['seconds'][b]) for b in range(first, last + 2)]
    if np.any(np.diff(boundaries) <= 0):
        return None
    paired = {i for i, _ in best['pairs']}
    used = {j for _, j in best['pairs']}
    bars, missing, extra = [], [], []
    for number, bar in enumerate(range(first, last + 1)):
        start, end = boundaries[number], boundaries[number + 1]
        notes = np.flatnonzero(bar_of == bar)
        gone = sum(int(i) not in paired for i in notes if T[i] <= written_at[-1])
        strays = sum(start - .04 <= t < end - .04 and j not in used and j >= best['skipped']
                     for j, t in enumerate(times) if not faint[j])
        left_out = bool(len(notes) >= 3 and gone >= .5 * len(notes))
        added = bool(strays >= max(4, .75 * len(notes)))
        if left_out:
            missing.append(bar + 1)
        if added:
            extra.append(bar + 1)
        bars.append({'bar': bar + 1, 'start': float(start), 'end': float(end),
                     'empty': not len(notes), 'missing': left_out, 'extra': added,
                     'quarters': float(chart['lengths'][bar] / 4), 'score_bpm': float(chart['bpms'][bar])})
    return {'bars': bars, 'missing': missing[:5], 'extra': extra[:5], 'first_time': float(played_at[0]),
            'whole': first == 0 and last == len(chart['lengths']) - 1, 'bar_count': len(chart['lengths'])}


def disagrees_with_file_alignment(score, audio, sr, placed):
    """For a whole take, `file_alignment` gives a second opinion on the bar lines."""
    fitted = align(score, audio, sr)
    if not fitted.get('confident'):
        return False
    lines = [bar['start'] for bar in placed['bars']] + [placed['bars'][-1]['end']]
    if len(fitted['times']) != len(lines):
        return False
    half = .5 * np.diff(lines).min()
    return bool(np.median(np.abs(np.subtract(fitted['times'], lines))) > half)


def analyze(audio, sr, events, score, *, title='', target=None, beats_per_bar=4, beat_factor=1,
            count_in=None, near_target=False, start_bar=None):
    """Tempo analysis of `events` against a chosen score.

    Falls back to the plain analysis, without bar numbers, when the take cannot
    be placed with confidence.
    """
    duration = len(audio) / sr
    base_bpm = float(score['notation']['bpm'])
    scale = float(target) / base_bpm if target else 1.0
    goal = base_bpm * scale
    meter = max(1, int(round((score['notation'].get('bars') or [{'ticks': 16}])[0]['ticks'] / 4)))
    events = sorted(events, key=lambda e: e['time'])
    pool = events if count_in != 'count' else tempo.split_lead_in(events, 'count')[0]
    placed = locate(score, pool, 1 / scale, start_bar)
    if placed and start_bar is None and placed['whole'] and disagrees_with_file_alignment(score, audio, sr, placed):
        placed = None
    if not placed:
        result = tempo.analyze_events(events, duration, goal, beats_per_bar, beat_factor, count_in, near_target)
        drop_bar_numbers(result)
        result['score'] = {'state': 'unmatched', 'title': title, 'message': UNMATCHED,
                           'start_bar': start_bar}
        return result
    # The score decides what is playing: hats written in it stay, hats before it
    # only counted the player in.
    start = placed['first_time'] - .02
    before = [e for e in events if e['time'] < start]
    used = events if count_in == 'played' else [e for e in events if e['time'] >= start]
    result = tempo.analyze_events(used, duration, goal, meter, beat_factor, 'played', near_target)
    if before and count_in != 'played':
        level = float(np.median([e.get('level', 0) for e in events]))
        count = [e for e in before if tempo.is_light(e, level) and placed['first_time'] - e['time'] < 8][-8:]
        result['count_in'] = {'count': len(count), 'times': [round(e['time'], 4) for e in count],
                              'mode': count_in or 'auto',
                              'label': f'하이햇 {len(count)}번 세고 시작한 것으로 봤어요' if count else ''}
    else:
        result['count_in']['mode'] = count_in or 'auto'
    if result['state'] == 'ok':
        grade(result, placed, scale, meter, target)
        result['score']['title'] = title
    else:
        result['score'] = {'state': 'unmatched', 'title': title, 'message': UNMATCHED}
    result['score']['start_bar'] = start_bar
    return result


def drop_bar_numbers(result):
    for spot in result.get('spots', []):
        spot.pop('bar_start', None)
        spot.pop('bar_end', None)
        spot['label'] = _spot_label(spot)


def _spot_label(spot, bars=None):
    word = '빨라짐' if spot['direction'] == 'fast' else '느려짐'
    place = ''
    if bars:
        place = f' ({bars[0]}마디)' if bars[0] == bars[1] else f' ({bars[0]}~{bars[1]}마디)'
    return f"{tempo._clock(spot['start'])}~{tempo._clock(spot['end'])}{place} {spot['percent']:.0f}% {word}"


def bar_state(bar, bpm, reference):
    """How one played bar went: its tempo within 2 percent, not the notes.

    A bar with nothing written in it says nothing about the player's tempo.
    """
    if bar['missing']:
        return 'missing'
    if bar['extra']:
        return 'extra'
    if bar['empty']:
        return 'rest'
    # Judged on the rounded numbers the screen shows.
    if abs(bpm - reference) <= .02 * reference + 1e-9:
        return 'ok'
    return 'fast' if bpm > reference else 'slow'


def grade(result, placed, scale, meter, target):
    """Replace the single reference with the written tempo of each bar."""
    bars = placed['bars']
    lines = [bar['start'] for bar in bars] + [bars[-1]['end']]

    def bar_at(time):
        return bars[int(np.clip(np.searchsorted(lines, time + .02, side='right') - 1, 0, len(bars) - 1))]

    rows = result['curve']
    # The curve counts in the analysed beat; bar numbers hold in any unit, but
    # written BPM can only be compared when both count quarter notes.
    units = [row['bpm'] / (60 * b['quarters'] / (b['end'] - b['start']))
             for row in rows for b in [bar_at(row['time'])]]
    comparable = abs(float(np.median(units)) - 1) <= .15
    if comparable:
        for row in rows:
            row['ref'] = round(bar_at(row['time'])['score_bpm'] * scale, 2)
        ratio = float(np.mean([abs(r['bpm'] / r['ref'] - 1) <= .02 for r in rows]))
        key, label = tempo.keep_verdict(ratio)
        result['keep'] = {'ratio': round(ratio, 3), 'percent': round(100 * ratio), 'key': key, 'label': label}
        result['spots'] = tempo._find_spots([{**r, 'bpm': r['bpm'] / r['ref']} for r in rows], 1.0, meter)
        references = sorted({round(b['score_bpm'] * scale, 2) for b in bars})
        result['reference'] = references[0] if len(references) == 1 else round(float(np.mean([r['ref'] for r in rows])), 2)
        result['reference_kind'] = 'target' if len(references) == 1 else 'score'
        goal = f"목표 {result['reference']:g}에" if len(references) == 1 else '악보 빠르기와 비교해'
        tail = {'faster': '후반으로 갈수록 빨라졌어요.', 'slower': '후반으로 갈수록 느려졌어요.'}.get(
            result['trend']['key'], {'good': '빠르기를 잘 지켰어요.', 'some': '중간에 조금 흔들렸어요.',
                                     'much': '빠르기가 많이 흔들렸어요.'}[key])
        if len(references) > 1:  # a written tempo change is not the player speeding up
            tail = {'good': '빠르기를 잘 지켰어요.', 'some': '중간에 조금 흔들렸어요.',
                    'much': '빠르기가 많이 흔들렸어요.'}[key]
            result['trend'] = {**result['trend'], 'key': 'written', 'label': '악보에 빠르기 변화'}
        result['message'] = f"{goal} 평균 {result['bpm_average']:.1f} BPM. {tail}"
    for spot in result['spots']:
        numbers = (bar_at(spot['start'])['bar'], bar_at(spot['end'])['bar'])
        spot['bar_start'], spot['bar_end'] = numbers
        spot['label'] = _spot_label(spot, numbers)
    report = []
    for b in bars:
        inside = [r['bpm'] for r in rows if b['start'] - .05 <= r['time'] < b['end'] - .05]
        bpm = float(np.median(inside)) if inside and comparable else 60 * b['quarters'] / (b['end'] - b['start'])
        bpm, reference = round(bpm, 1), round(b['score_bpm'] * scale, 1)
        report.append({'bar': b['bar'], 'time': round(b['start'], 3), 'bpm': bpm,
                       'reference': reference, 'state': bar_state(b, bpm, reference)})
    result['score'] = {'state': 'aligned', 'message': f"{bars[0]['bar']}마디부터 {bars[-1]['bar']}마디까지 친 것으로 봤어요",
                       'first_bar': bars[0]['bar'], 'last_bar': bars[-1]['bar'], 'bars': report,
                       'bar_count': placed['bar_count'], 'end': round(bars[-1]['end'], 3),
                       'missing': placed['missing'], 'extra': placed['extra']}
