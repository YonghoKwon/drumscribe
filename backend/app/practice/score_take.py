"""Find where a take sits in a chosen score, and grade tempo against its bars.

`file_alignment` fits the whole score and `compare` assumes 4/4 at one tempo, so
neither can place a partial take. This matches the detected attacks (kick, snare
or cymbal) against the written notes, starting anywhere, on the written tempo
map. A position is reported only when no other position explains the playing
nearly as well; otherwise the take is analysed without the score.
"""
import numpy as np

from backend.app.practice import tempo
from backend.app.practice.compare import FAMILIES
from backend.app.practice.file_alignment import align

UNMATCHED = '악보와 맞추지 못해 박자만 분석했어요'
BAND_OF = {'kick': 'kick', 'snare': 'snare', 'tom': 'snare', 'hat': 'cymbal', 'cymbal': 'cymbal'}
MIN_NOTES = 16
MIN_EXPLAINED = .85  # share of written and of played attacks that must pair up
MAX_BAND_ERRORS = .2  # kick/snare disagreements per paired attack
MARGIN_SHARE, MARGIN_MIN = .04, 4  # how much worse the next position must be
ANCHORS = 12  # played attacks that may be the first one of the score section
PROBE = 16  # written attacks tried before a start position is followed through


def written(score):
    """Distinct written attacks: tick, bands, seconds at the written tempo."""
    notation = score['notation']
    bars = notation.get('bars') or []
    if not bars:
        beats, unit = map(int, notation.get('time_signature', '4/4').split('/'))
        bars = [dict(ticks=beats * 16 / unit)] * int(notation['measure_count'])
    lengths = np.array([float(bar['ticks']) for bar in bars])
    bpms = np.array([float(bar.get('bpm') or notation['bpm']) for bar in bars])
    starts = np.concatenate(([0], np.cumsum(lengths)))
    seconds = np.concatenate(([0], np.cumsum(lengths * 15 / bpms)))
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
            'starts': starts, 'seconds': seconds, 'bpms': bpms, 'lengths': lengths}


def _merged(onsets):
    """(time, bands, faint) per attack; a faint one need not be written."""
    levels = [o['level'] for o in onsets if o.get('level')]
    floor = .25 * float(np.median(levels)) if levels else 0
    result = []
    for onset in sorted(onsets, key=lambda o: o['time']):
        if result and onset['time'] - result[-1][0] < .03:
            result[-1][1].update(onset['bands'])
        else:
            result.append([float(onset['time']), set(onset['bands']), onset.get('level', floor) < floor])
    return result


def _walk(chart, times, bands, faint, i, j, ratio, limit=None):
    """Follow the score from written attack `i` at played attack `j`."""
    T, wanted = chart['times'], chart['bands']
    n, last = len(times), times[-1]
    pairs, missed, stray, wrong = [(i, j)], 0, 0, _differs(wanted[i], bands[j])
    at, anchor, k, r = times[j], T[i], j + 1, ratio
    stop = len(T) if limit is None else min(len(T), i + limit)
    for s in range(i + 1, stop):
        gap = T[s] - anchor
        predicted = at + gap * r
        sixteenth = (T[s] - T[s - 1]) * r
        tolerance = min(.07, max(.035, .45 * min(sixteenth, .16)))
        if predicted > last + tolerance:
            break
        while k < n and times[k] < predicted - tolerance:
            stray += not faint[k]
            k += 1
        if k < n and times[k] <= predicted + tolerance:
            best = k
            if k + 1 < n and abs(times[k + 1] - predicted) < abs(times[k] - predicted):
                best, stray = k + 1, stray + (not faint[k])
            error = times[best] - predicted
            pairs.append((s, best))
            wrong += _differs(wanted[s], bands[best])
            r = min(max(r + .06 * error / max(gap, .25), ratio * .85), ratio * 1.18)
            at, anchor, k = predicted + .5 * error, T[s], best + 1
        else:
            missed += 1
    else:
        s = stop
    if limit is None:
        stray += sum(not f for f in faint[k:])
    return pairs, missed, stray, wrong


def _differs(written_bands, played_bands):
    """Kick and snare disagreements. A kick often sounds in the snare band too,
    so the snare is judged only where no kick is written."""
    kick = 'kick' in written_bands
    wrong = kick != ('kick' in played_bands)
    return int(wrong) + int(not kick and ('snare' in written_bands) != ('snare' in played_bands))


def search(chart, onsets, ratio):
    """Every plausible placement, best first; `ratio` is played/written seconds."""
    played = _merged(onsets)
    times, bands, faint = [r[0] for r in played], [r[1] for r in played], [r[2] for r in played]
    if len(times) < MIN_NOTES or len(chart['ticks']) < MIN_NOTES:
        return [], times, faint
    # Attacks before the section cost an error each, except a short run of hats.
    skipped, hats, cost = [], 0, 0
    for j in range(min(ANCHORS, len(times))):
        skipped.append(cost)
        if faint[j]:
            continue
        if bands[j] <= {'cymbal'} and hats < 8:
            hats += 1
        else:
            cost += 1
    probes = []
    for i in range(len(chart['ticks'])):
        for j in range(len(skipped)):
            if _differs(chart['bands'][i], bands[j]):
                continue
            for factor in (.94, 1, 1.06):
                pairs, missed, stray, wrong = _walk(chart, times, bands, faint, i, j, ratio * factor, PROBE)
                errors = skipped[j] + missed + stray + wrong
                if errors <= .5 * PROBE:
                    probes.append((errors, i, j, factor))
    if not probes:
        return [], times, faint
    probes.sort()
    floor = probes[0][0]
    found = []
    for errors, i, j, factor in [p for p in probes if p[0] <= floor + 3][:900]:
        pairs, missed, stray, wrong = _walk(chart, times, bands, faint, i, j, ratio * factor)
        found.append({'cost': skipped[j] + missed + stray + wrong, 'pairs': pairs, 'missed': missed,
                      'stray': stray, 'wrong': wrong, 'skipped': j})
    found.sort(key=lambda f: (f['cost'], -len(f['pairs'])))
    return found, times, faint


def _same_reading(a, b):
    """Two placements that give the played attacks the same written places."""
    one, two = {j: i for i, j in a['pairs']}, {j: i for i, j in b['pairs']}
    shared = one.keys() & two.keys()
    if len(shared) < .5 * min(len(one), len(two)):
        return False
    return sum(one[j] == two[j] for j in shared) >= .8 * len(shared)


def locate(score, onsets, played_ratio):
    """The one convincing placement of the take in the score, or None."""
    chart = written(score)
    found, times, faint = search(chart, onsets, played_ratio)
    if not found:
        return None
    best = found[0]
    paired = len(best['pairs'])
    written_span = paired + best['missed']
    played_span = paired + best['stray']
    if (paired < MIN_NOTES or paired / written_span < MIN_EXPLAINED or paired / played_span < MIN_EXPLAINED
            or best['wrong'] / paired > MAX_BAND_ERRORS):
        return None
    margin = max(MARGIN_MIN, MARGIN_SHARE * written_span)
    for other in found[1:]:
        if other['cost'] - best['cost'] >= margin:
            break
        if not _same_reading(best, other):
            return None
    return _bars(chart, best, times, faint)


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
        if len(notes) >= 3 and gone >= .5 * len(notes):
            missing.append(bar + 1)
        if strays >= max(3, .5 * len(notes)):
            extra.append(bar + 1)
        bars.append({'bar': bar + 1, 'start': float(start), 'end': float(end),
                     'quarters': float(chart['lengths'][bar] / 4), 'score_bpm': float(chart['bpms'][bar])})
    return {'bars': bars, 'missing': missing[:5], 'extra': extra[:5], 'first_time': float(played_at[0]),
            'whole': first == 0 and last == len(chart['lengths']) - 1}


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
            count_in=None, near_target=False):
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
    placed = locate(score, pool, 1 / scale)
    if placed and placed['whole'] and disagrees_with_file_alignment(score, audio, sr, placed):
        placed = None
    if not placed:
        result = tempo.analyze_events(events, duration, goal, beats_per_bar, beat_factor, count_in, near_target)
        drop_bar_numbers(result)
        result['score'] = {'state': 'unmatched', 'title': title, 'message': UNMATCHED}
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
        report.append({'bar': b['bar'], 'time': round(b['start'], 3), 'bpm': round(bpm, 1),
                       'reference': round(b['score_bpm'] * scale, 1)})
    result['score'] = {'state': 'aligned', 'message': f"{bars[0]['bar']}마디부터 {bars[-1]['bar']}마디까지 친 것으로 봤어요",
                       'first_bar': bars[0]['bar'], 'last_bar': bars[-1]['bar'], 'bars': report,
                       'missing': placed['missing'], 'extra': placed['extra']}
