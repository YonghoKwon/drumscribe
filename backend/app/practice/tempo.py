"""Offline tempo check of one recording: attacks, beats, and plain verdicts.

Everything the result screen shows is computed here and returned as JSON-ready
data. No transcription model is used.
"""
import math

import numpy as np
from scipy import ndimage

RUN_GAP = .7  # seconds: hits closer than this belong to one run
BANDS = ('kick', 'snare', 'cymbal')
MIN_BEATS, MIN_HITS = 16, 24
STRAIGHT = (0, .25, .5, .75, 1)
TRIPLET = (0, 1 / 3, 2 / 3, 1)
FRAME = .0087  # beat-phase search step, seconds
NEAR = 1.08  # within this ratio of the target counts as playing on it
CLEARLY = .95  # a beat elsewhere must repeat better than the near one by 1/this
STRETCH = 16  # seconds: a far beat must also win stretch by stretch
EXPLAINED = .8  # a near beat repeating this well needs no other reading
# How much an attack at each position inside a beat supports that beat phase.
SUPPORT = {0: 1.0, .5: .65, .25: .4, .75: .4, 1 / 3: .4, 2 / 3: .4, 1: 1.0}


# ---------------------------------------------------------------- attacks

def detect(audio, sr):
    """Attack times (seconds) with strength, band membership and timbre.

    `low` is the share of the new energy below 1 kHz (hi-hat and sticks have
    little), `sustain` what is left after 200 ms, `rise` the largest energy jump
    and `attack` the first 12 ms against 25-45 ms (a swelling voice is small).
    """
    played = np.asarray(audio, dtype=np.float32)
    if played.ndim > 1:
        played = np.nan_to_num(played).mean(axis=1)
    if len(played) < sr // 2:
        return []
    size = 1024 if sr >= 32000 else 512
    hop = max(1, round(sr * .0029))
    lead = sr // 5  # room tone in front, so an attack at the very start still rises
    # One buffer for all that follows, with silence at both ends for the frames:
    # further copies of ten minutes would not fit where this runs in a browser.
    padded = np.zeros(size // 2 + lead + len(played) + size, dtype=np.float32)
    audio = padded[size // 2:-size]
    audio[lead:] = played
    del played
    np.nan_to_num(audio[lead:], copy=False)
    peak = float(np.quantile(np.abs(audio[lead:]), .9995, overwrite_input=True))
    if peak < 1e-4:
        return []
    audio /= peak
    blocks = audio[lead:lead + (len(audio) - lead) // 512 * 512].reshape(-1, 512)
    floor = float(np.quantile(np.sqrt(np.mean(blocks ** 2, axis=1)), .05))
    audio[:lead] = np.random.default_rng(0).standard_normal(lead).astype(np.float32) * floor
    window = np.hanning(size).astype(np.float32)
    # Energy is pooled into log-spaced bands before looking for rises, so the
    # bin-to-bin flutter of steady noise does not count as attacks.
    frequency = np.fft.rfftfreq(size, 1 / sr)
    edges = np.unique(np.searchsorted(frequency, np.geomspace(30, min(16000, sr * .48), 33)))
    # Not sliding_window_view(...)[::hop]: a view of every sample is too large for 32-bit Python in the browser.
    frames = np.lib.stride_tricks.as_strided(padded, ((len(padded) - size) // hop + 1, size),
                                             (hop * padded.itemsize, padded.itemsize), writeable=False)
    flux = np.zeros(len(frames))
    tail = None
    for start in range(0, len(frames), 1000):
        power = np.abs(np.fft.rfft(frames[start:start + 1000] * window, axis=1)) ** 2
        power = np.add.reduceat(power[:, :edges[-1]], edges[:-1], axis=1)
        level = np.log1p(3 * np.sqrt(power)).astype(np.float32)
        joined = level if tail is None else np.vstack((tail, level))
        rise = np.maximum(0, joined[2:] - joined[:-2])
        first = start + (2 if tail is None else 0)
        flux[first:first + len(rise)] = rise.mean(axis=1)
        tail = level[-2:]
    reference = float(np.quantile(flux, .99))
    if reference <= 0:
        return []
    local = ndimage.maximum_filter1d(flux, 2 * round(.030 * sr / hop) + 1)
    mean = ndimage.uniform_filter1d(flux, round(.20 * sr / hop))
    picks = np.flatnonzero((flux == local) & (flux > mean + .10 * reference) & (flux > .16 * reference))

    envelope = _loudest_near(audio, max(3, round(.001 * sr)))
    events = []
    for index in picks:
        centre = int(index * hop)
        lo, hi = max(0, centre - round(.008 * sr)), min(len(audio), centre + round(.022 * sr))
        if hi - lo < 8:
            continue
        before = envelope[max(0, lo - round(.015 * sr)):lo]
        floor = float(np.median(before)) if len(before) else 0.0
        section = envelope[lo:hi]
        above = np.flatnonzero(section > floor + .3 * (float(section.max()) - floor))
        sample = lo + int(above[0]) if len(above) else centre
        time = sample / sr
        if events and time - events[-1]['time'] < .028:
            if flux[index] > events[-1]['strength']:
                events[-1]['strength'] = float(flux[index])
            continue
        events.append({'time': time, 'strength': float(flux[index]), 'sample': sample})
    _describe(events, audio, sr)
    for event in events:
        event['time'] = max(0.0, event['time'] - lead / sr)
    return events


def _loudest_near(audio, size, step=1 << 20):
    """maximum_filter1d of |audio|, a stretch at a time: SciPy copies each line it filters four times over."""
    result = np.empty_like(audio)
    for start in range(0, len(audio), step):
        first = max(0, start - size)
        near = ndimage.maximum_filter1d(np.abs(audio[first:start + step + size]), size)
        result[start:start + step] = near[start - first:start - first + step]
    return result


def _describe(events, audio, sr):
    if not events:
        return
    length = round(.045 * sr)
    size = 4096
    frequency = np.fft.rfftfreq(size, 1 / sr)
    window = np.hanning(2 * length)[length:]  # decays from the attack onward
    edges = np.geomspace(40, min(16000, sr * .48), 21)
    bins = [(frequency >= a) & (frequency < b) for a, b in zip(edges[:-1], edges[1:])]
    groups = [(frequency >= 30) & (frequency < 150), (frequency >= 180) & (frequency < 1200),
              (frequency >= 5000) & (frequency < 16000)]
    low, audible = (frequency >= 30) & (frequency < 1000), (frequency >= 30) & (frequency < 16000)
    broad = [(frequency >= a) & (frequency < b) for a, b in ((30, 180), (180, 3000), (3000, 16000))]
    rises = []
    starts = [event.pop('sample') for event in events]
    for start, upcoming, event in zip(starts, [*starts[1:], len(audio) + sr], events):

        def power(a):
            part = audio[max(0, a):max(0, a) + length]
            part = np.pad(part, (0, length - len(part)))
            return np.abs(np.fft.rfft(part * window, size)) ** 2

        after, before = power(start - round(.002 * sr)), power(start - length - round(.004 * sr))
        rise = np.maximum(0, after - before)
        rises.append([float(rise[g].sum()) for g in groups])

        def rms(a, b):
            part = audio[max(0, start + a):max(0, start + b)]
            return float(np.sqrt(np.mean(part ** 2))) if len(part) else 0.0

        event['level'] = rms(0, length)
        event['low'] = float(rise[low].sum() / max(rise[audible].sum(), 1e-12))
        # How much still rings .2 s later, or just before the next hit if that
        # comes sooner: the next hit must not count as this one ringing on.
        late = min(round(.2 * sr), upcoming - start - round(.05 * sr))
        event['sustain'] = rms(late, late + round(.045 * sr)) / max(event['level'], 1e-9) \
            if late >= round(.1 * sr) else 0.0
        event['rise'] = float(max(after[g].sum() / (before[g].sum() + 1e-9) for g in broad))
        event['attack'] = rms(0, round(.012 * sr)) / max(rms(round(.025 * sr), length), 1e-9)
        event['timbre'] = np.array([10 * math.log10(float(after[b].sum()) + 1e-6) for b in bins])
    rises = np.array(rises)
    scale = np.maximum(np.quantile(rises, .9, axis=0), 1e-12)
    for event, row in zip(events, rises / scale):
        event['bands'] = [BANDS[i] for i in range(3) if row[i] >= .25] or [BANDS[int(np.argmax(row))]]


def is_light(event, level):
    """Hi-hat or stick alone: nothing from kick, snare, toms or a crash."""
    if 'low' not in event:
        return event['bands'] == ['cymbal']
    # A foot-closed hi-hat carries a little thump; faint and cymbal-only it is still a hat.
    if event['bands'] == ['cymbal'] and event['level'] < .1 * level:
        return True
    return event['low'] < .25 and not (event['sustain'] > .35 and event['level'] >= level)


def split_lead_in(events, mode=None):
    """(playing, count-in hits): what was actually played, and what led into it.

    One to eight hi-hat or stick hits before the first other drum are a count-in;
    nine or more are playing. `mode` 'played' or 'count' overrides that. Stray
    taps well before the start, talk and noise are dropped.
    """
    if len(events) < 8:
        return events, []
    # A short flurry three seconds or more before anything else is not the song.
    while True:
        gap = next((i for i in range(1, min(9, len(events) - 8))
                    if events[i]['time'] - events[i - 1]['time'] >= 3), None)
        if gap is None or events[gap - 1]['time'] - events[0]['time'] >= 2:
            break
        events = events[gap:]
    body = events[max(8, len(events) // 4):]
    described = 'timbre' in events[0]
    level = float(np.median([e['level'] for e in body])) if described else 0.0
    timbres = np.array([e['timbre'] for e in body]) if described else None

    def real(i):
        # Something was struck: energy jumps and then dies away. Noise hardly
        # jumps; a voice swells and holds.
        event = events[i]
        if not described:
            return True
        following = events[i + 1] if i + 1 < len(events) else None  # may excuse a long tail
        followed = following and following['time'] - event['time'] < .26 and following['rise'] >= 2
        held = event['sustain'] > .8 and (event['attack'] < .8 or not followed)
        return event['rise'] >= 2 and not held

    def entry_hit(i):
        event = events[i]
        if is_light(event, level) or not real(i):
            return False
        if not described or event['level'] >= level:
            return True
        return float(np.sqrt(np.mean((timbres - event['timbre']) ** 2, axis=1)).min()) <= 7

    entry = next((i for i in range(min(len(events), max(12, len(events) // 3))) if entry_hit(i)), 0)
    # Ghost notes and a fill can sound unlike the rest of the playing. Drum
    # strokes that run straight into it are part of it: it starts at the first.
    following = entry
    for i in range(entry - 1, -1, -1):
        if events[following]['time'] - events[i]['time'] >= RUN_GAP:
            break
        # A tom that rings on was still struck: it rises fast, unlike talk.
        struck = real(i) or events[i]['rise'] >= 2 and events[i]['attack'] >= .6
        if struck and events[i]['bands'] != ['cymbal'] and not is_light(events[i], level):
            entry = i
        if struck:
            following = i
    playing = events[entry:]
    if not entry:
        return playing, []
    count, upcoming = [], playing[0]['time']
    for i in range(entry - 1, -1, -1):
        event = events[i]
        if not (is_light(event, level) and real(i)):
            continue
        if upcoming - event['time'] >= 3:
            break
        upcoming = event['time']
        count.insert(0, event)
    # A hat that flams just ahead of the first drum belongs to that stroke.
    while count and playing[0]['time'] - count[-1]['time'] < .06:
        count.pop()  # the stroke is timed at the drum
    if mode == 'played' or len(count) > 8 and mode != 'count':
        return [*count, *playing], []
    return playing, count


# ---------------------------------------------------------------- beats

def _repetition(times):
    """weights -> (seconds -> how much the weighted hits repeat that far apart)."""
    step = .005
    length = times[-1] - times[0]

    def of(*weights):
        total = 0
        for row in weights:
            train = np.zeros(int(length / step) + 8)
            np.add.at(train, ((times - times[0]) / step).astype(int), row)
            train = ndimage.gaussian_filter1d(train, 3)
            n = 1 << int(math.ceil(math.log2(len(train) * 2)))
            total = total + np.fft.irfft(np.abs(np.fft.rfft(train, n)) ** 2, n)[:len(train)]
        correlation = np.maximum(total / max(total[0], 1e-9), 0)
        return lambda seconds: np.interp(seconds / step, np.arange(len(correlation)), correlation, right=0)

    return of


def _evidence(times, strengths, bands):
    """(periods, longest) -> how well each instrument repeats after two, four and
    eight of those beats: the pattern test."""
    length = times[-1] - times[0]
    each = _repetition(times)(*(strengths * np.array([name in b for b in bands]) for name in BANDS))

    def of(periods, longest):
        # Only lags that the performance can show for every candidate compared.
        lags = [k for k in (2, 4, 8) if k * longest <= .75 * length] or [2]
        # Fewer hit pairs overlap at a long lag; make up for it, but never beyond one.
        return sum(np.minimum(1, each(k * periods) / np.maximum(1 - k * periods / length, .25)) for k in lags) / len(lags)

    return of


def _stretches_favour(times, strengths, bands, far, close, longest):
    """The same test stretch by stretch: a slowly drifting tempo smears long
    lags over a whole take, and then a meaningless gap must not decide."""
    votes = 0.0
    for begin in np.arange(times[0], max(times[0], times[-1] - STRETCH) + 1e-9, STRETCH / 2):
        inside = np.flatnonzero((times >= begin) & (times <= begin + STRETCH))
        if len(inside) < 8:
            continue
        seen = _evidence(times[inside], strengths[inside], [bands[i] for i in inside])
        margin = seen(far, longest) * CLEARLY - seen(close, longest).max()
        votes += float(np.clip(margin, -.05, .05))
    return votes > 0


def overall_period(times, strengths, bands, target=None, factor=1):
    """Beat period in seconds from repetition across the whole performance.

    A candidate is scored by where kick and snare repeat (one, two and four
    beats) and what repeats at the half beat. `evidence` is how well each
    instrument repeats after two, four and eight of its beats: the pattern test.

    With a target, the beat near the target stands if the pattern repeats well on
    it, or unless a beat elsewhere makes the pattern repeat clearly better, over the
    whole take and in the balance of its stretches. Other metres of the same playing (3/4,
    2/3, 4/3 ...) score well on short lags but not on that test, while playing
    that really is faster or slower leaves nothing repeating near the target.
    """
    length = times[-1] - times[0]
    repetition = _repetition(times)
    drums = np.array([bool({'kick', 'snare'} & set(b)) for b in bands])
    every = repetition(strengths)
    skeleton = repetition(strengths * np.where(drums, 1.0, .1))
    evidence = _evidence(times, strengths, bands)

    def structure(bpms):
        p = 60 / bpms
        return skeleton(p) + .5 * skeleton(2 * p) + .5 * skeleton(4 * p) + every(p / 2)

    def natural(bpms, spread):
        return np.exp(-.5 * (np.log2(bpms / 108) / spread) ** 2)

    if not target:
        bpms = np.geomspace(55, 200, 600)
        score = structure(bpms) * natural(bpms, .45) * (.3 + evidence(60 / bpms, 60 / 80))
        return float(60 / bpms[int(np.argmax(score))]) / factor
    close = np.geomspace(target / NEAR, target * NEAR, 120)
    near = close[int(np.argmax(structure(close)))]
    bpms = np.geomspace(target / 1.42, target * 1.42, 500)
    bpms = bpms[np.abs(np.log(bpms / target)) > math.log(NEAR)]
    bound = np.exp(-.5 * (np.maximum(0, np.abs(np.log2(bpms / target)) - .42) / .15) ** 2)
    score = structure(bpms) * natural(bpms, .7) * bound
    far = bpms[int(np.argmax(score * evidence(60 / bpms, 60 / bpms.min()) ** 2))]
    longest = 60 / min(far, near)
    here = evidence(60 / close, longest).max()
    clearly = here < EXPLAINED and evidence(60 / far, longest) * CLEARLY > here \
        and _stretches_favour(times, strengths, bands, 60 / far, 60 / close, longest)
    return float(60 / (far if clearly else near)) / factor


def _support(phase_seconds, period):
    """Support of an attack at each phase of one beat, minus the chance level."""
    value = np.zeros_like(phase_seconds)
    for position, weight in SUPPORT.items():
        distance = phase_seconds - position * period
        value = np.maximum(value, weight * np.exp(-.5 * (distance / .018) ** 2))
    return value - value.mean()


def beat_times(times, weights, period):
    """Most consistent beat sequence; tempo may change only at beat starts."""
    lengths = np.arange(max(8, int(period / 1.25 / FRAME)), int(math.ceil(period * 1.25 / FRAME)) + 1)
    starts = np.concatenate(([0], np.cumsum(lengths)[:-1]))
    ends = starts + lengths - 1
    states = int(lengths.sum())
    support = np.concatenate([_support(np.arange(n) * FRAME, n * FRAME) for n in lengths])
    ratio = np.abs(np.log(lengths[:, None] / lengths[None, :]))
    change = np.where(ratio < .12, -25 * ratio, -np.inf)  # [from, to]
    origin = times[0] - .05
    frames = int((times[-1] - origin + .05) / FRAME) + 1
    activation = np.zeros(frames)
    np.add.at(activation, np.rint((times - origin) / FRAME).astype(int).clip(0, frames - 1), weights)
    previous = np.arange(states) - 1
    previous[starts] = ends
    back = np.zeros((frames, len(lengths)), dtype=np.int16)
    score = support * activation[0]
    columns = np.arange(len(lengths))
    for t in range(1, frames):
        choices = score[ends][:, None] + change
        score = score[previous]
        back[t] = choices.argmax(axis=0)
        score[starts] = choices[back[t], columns]
        if activation[t]:
            score += support * activation[t]
    state = int(score.argmax())
    tempo = int(np.searchsorted(starts, state, side='right') - 1)
    phase = state - int(starts[tempo])
    beats = []
    t = frames - 1
    while t >= 0:
        if phase == 0:
            beats.append(origin + t * FRAME)
            tempo = int(back[t, tempo]) if t else tempo
            phase = int(lengths[tempo]) - 1
        else:
            phase -= 1
        t -= 1
    beats = beats[::-1] or [times[0]]
    step = np.diff(beats)
    head = float(step[0]) if len(step) else period
    foot = float(step[-1]) if len(step) else period
    while beats[0] > times[0] - 1e-9:
        beats.insert(0, beats[0] - head)
    while beats[-1] < times[-1] + 1e-9:
        beats.append(beats[-1] + foot)
    return np.array(beats)


def positions(times, beats):
    """Musical position (in beats) of each attack on a straight or triplet grid."""
    index = np.clip(np.searchsorted(beats, times, side='right') - 1, 0, len(beats) - 2)
    fraction = (times - beats[index]) / (beats[index + 1] - beats[index])
    result = np.zeros(len(times))
    for k in np.unique(index):
        chosen = index == k
        straight, triplet = (np.array(g)[np.abs(fraction[chosen, None] - np.array(g)).argmin(axis=1)]
                             for g in (STRAIGHT, TRIPLET))
        use = (np.sum((fraction[chosen] - triplet) ** 2) < .5 * np.sum((fraction[chosen] - straight) ** 2))
        result[chosen] = k + (triplet if use else straight)
    return result


def line(x, t, weights):
    """Robust weighted straight line t = origin + x * seconds."""
    w = weights
    for _ in range(4):
        total = w.sum()
        mx, mt = np.dot(w, x) / total, np.dot(w, t) / total
        spread = np.dot(w, (x - mx) ** 2)
        if spread <= 1e-9:
            return None
        seconds = np.dot(w, (x - mx) * (t - mt)) / spread
        origin = mt - seconds * mx
        residual = np.abs(t - origin - seconds * x)
        limit = max(.006, 2 * float(np.median(residual)))
        w = weights * np.minimum(1, limit / np.maximum(residual, 1e-9))
    return float(origin), float(seconds)


def local_line(x, t, weights, at, half, fallback):
    """Line through the attacks within +-half beats of position `at`."""
    lo, hi = max(0, at - half), at + half
    lo, hi = min(lo, max(x[0], x[-1] - 2 * half)), max(hi, min(x[-1], x[0] + 2 * half))  # keep width at edges
    a, b = np.searchsorted(x, lo - 1e-6), np.searchsorted(x, hi + 1e-6, side='right')
    if b - a < 4 or x[b - 1] - x[a] < 2:
        return fallback
    fitted = line(x[a:b], t[a:b], weights[a:b])
    if not fitted or not .75 < fitted[1] / fallback[1] < 1.33:
        return fallback
    return fitted


def fit_segment(events, period, beats_per_bar):
    times = np.array([e['time'] for e in events])
    weights = np.array([e['weight'] for e in events])
    beats = beat_times(times, weights, period)
    x = positions(times, beats)
    x -= math.floor(x[0] + .25)  # the first hit is on beat one
    whole = line(x, times, weights)
    if not whole or whole[1] <= 0:
        return None
    order = np.argsort(x, kind='stable')
    fraction = np.round((x - np.floor(x)) * 12).astype(int) % 12
    offset = np.zeros(len(x))
    for _ in range(3):
        adjusted = times - offset
        fitted = np.array([np.dot(local_line(x[order], adjusted[order], weights[order], at, beats_per_bar, whole),
                                  (1, at)) for at in x])
        residual = times - fitted
        # A repeated position such as a swung eighth is feel, not unevenness.
        for value in np.unique(fraction):
            chosen = fraction == value
            if value and chosen.sum() >= 8:
                offset[chosen] = float(np.median(residual[chosen]))
    adjusted = times - offset
    grid = np.arange(math.floor(x.min() + .5), math.floor(x.max() + .5) + 1)
    curve = []
    for beat in grid:
        origin, seconds = local_line(x[order], adjusted[order], weights[order], beat, beats_per_bar, whole)
        curve.append((origin + beat * seconds, 60 / seconds))
    for event, position, value in zip(events, x, residual - offset):
        event['position'], event['deviation'] = float(position), float(value)
    first = local_line(x[order], adjusted[order], weights[order], x.min(), beats_per_bar, whole)
    last = local_line(x[order], adjusted[order], weights[order], x.max(), beats_per_bar, whole)
    seconds = (last[0] + last[1] * x.max()) - (first[0] + first[1] * x.min())
    return {'events': events, 'beats': float(x.max() - x.min()), 'seconds': float(seconds),
            'grid': grid, 'curve': curve}


# ---------------------------------------------------------------- verdicts

def keep_verdict(ratio):
    return ('good', '잘 지켰어요') if ratio >= .8 else ('some', '조금 흔들렸어요') if ratio >= .5 else ('much', '많이 흔들렸어요')


def even_verdict(ms):
    return ('even', '고르게') if ms <= 12 else ('uneven', '조금 들쭉날쭉') if ms <= 20 else ('rough', '들쭉날쭉')


def _clock(seconds):
    return f'{int(seconds) // 60}:{int(seconds) % 60:02d}'


def _find_spots(rows, reference, beats_per_bar):
    spots = []
    for segment in sorted({r['segment'] for r in rows}):
        part = [r for r in rows if r['segment'] == segment]
        runs = []
        for i, row in enumerate(part):
            change = row['bpm'] / reference - 1
            if abs(change) <= .03:
                continue
            sign = 1 if change > 0 else -1
            if runs and runs[-1][2] == sign and i - runs[-1][1] <= 3:
                runs[-1][1] = i
            else:
                runs.append([i, i, sign])
        for a, b, sign in runs:
            if b - a + 1 < 4:
                continue
            percent = float(np.median([abs(r['bpm'] / reference - 1) for r in part[a:b + 1]])) * 100
            start, end = part[a]['time'], part[b]['time']
            bars = [part[a]['beat'] // beats_per_bar + 1, part[b]['beat'] // beats_per_bar + 1]
            word = '빨라짐' if sign > 0 else '느려짐'
            spots.append({'start': start, 'end': end, 'bar_start': bars[0], 'bar_end': bars[1],
                          'percent': round(percent, 1), 'direction': 'fast' if sign > 0 else 'slow',
                          'label': f'{_clock(start)}~{_clock(end)} ({bars[0]}~{bars[1]}마디) {percent:.0f}% {word}',
                          'severity': percent * (b - a + 1)})
    spots.sort(key=lambda s: -s['severity'])
    for spot in spots:
        del spot['severity']
    return spots[:5]


def analyze(audio, sr, target=None, beats_per_bar=4, beat_factor=1, count_in=None, near_target=False):
    return analyze_events(detect(audio, sr), len(audio) / sr, target, beats_per_bar, beat_factor, count_in,
                          near_target)


def analyze_events(events, duration, target=None, beats_per_bar=4, beat_factor=1, count_in=None,
                   near_target=False):
    """`events`: attacks with time, strength, bands (timbre/level optional).

    `beat_factor` .5 or 2 halves or doubles the automatically chosen beat.
    `count_in` 'played' or 'count' overrides how leading hi-hats are read.
    `near_target` takes the target as the beat instead of choosing one.
    """
    result = {'state': 'too_short', 'message': '분석하기엔 짧아요', 'duration': round(float(duration), 3),
              'target': target, 'beats_per_bar': beats_per_bar, 'beat_factor': beat_factor,
              'hits': len(events), 'beats': 0}
    playing, count = split_lead_in(sorted(events, key=lambda e: e['time']), count_in)
    events = [dict(e) for e in playing]
    label = f'하이햇 {len(count)}번 세고 시작한 것으로 봤어요' if count else ''
    result.update(hits=len(events), start_time=round(events[0]['time'], 4) if events else None,
                  count_in={'count': len(count), 'times': [round(e['time'], 4) for e in count],
                            'mode': count_in or 'auto', 'label': label})
    if len(events) < 8:
        return result
    strength = float(np.median([e['strength'] for e in events])) or 1.0
    for event in events:
        event['weight'] = float(np.clip(event['strength'] / strength, .25, 1.5))
    times = np.array([e['time'] for e in events])
    period = 60 / target / beat_factor if near_target and target else \
        overall_period(times, np.array([e['weight'] for e in events]), [e['bands'] for e in events],
                       target, beat_factor)
    # A rest of four beats or more starts a new run of beats.
    cuts = [0, *(np.flatnonzero(np.diff(times) > 4.5 * period) + 1).tolist(), len(events)]
    segments = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a >= 8 and times[b - 1] - times[a] >= 4 * period:
            segment = fit_segment(events[a:b], period, beats_per_bar)
            if segment:
                segments.append(segment)
    beats = sum(s['beats'] for s in segments)
    hits = sum(len(s['events']) for s in segments)
    result.update(hits=hits, beats=int(round(beats)))
    if beats < MIN_BEATS - .5 or hits < MIN_HITS:
        return result

    rows, base = [], 0
    for number, segment in enumerate(segments):
        for beat, (time, bpm) in zip(segment['grid'], segment['curve']):
            rows.append({'time': round(float(time), 3), 'beat': base + int(beat), 'bpm': round(float(bpm), 2),
                         'segment': number})
        segment['base'] = base
        base += int(segment['grid'][-1]) + 1
    average = 60 * beats / sum(s['seconds'] for s in segments)
    reference = float(target) if target else float(np.median([r['bpm'] for r in rows]))
    ratio = float(np.mean([abs(r['bpm'] / reference - 1) <= .02 for r in rows]))
    onsets = []
    for number, segment in enumerate(segments):
        for e in segment['events']:
            onsets.append({'time': round(e['time'], 4), 'bands': e['bands'], 'segment': number,
                           'beat': round(segment['base'] + e['position'], 3),
                           'deviation_ms': round(1000 * e['deviation'], 1)})
    spread = float(np.median([abs(o['deviation_ms']) for o in onsets]))

    share = max(8, len(rows) // 5)

    def pace(part):
        same = [(b['time'] - a['time']) for a, b in zip(part[:-1], part[1:]) if a['segment'] == b['segment']]
        return 60 * len(same) / sum(same) if same else float(np.median([r['bpm'] for r in part]))

    first, last = pace(rows[:share]), pace(rows[-share:])
    change = 100 * (last / first - 1)
    if abs(change) <= 2:
        trend_key, trend_label = 'same', '그대로'
    else:
        trend_key = 'faster' if change > 0 else 'slower'
        trend_label = f'{abs(change):.0f}% {"빨라짐" if change > 0 else "느려짐"}'

    habits = {}
    for band in BANDS:
        values = [o['deviation_ms'] for o in onsets if band in o['bands']]
        ms = float(np.median(values)) if values else 0.0
        if len(values) < 20 or abs(ms) < 8:
            key, label = 'none', '뚜렷한 버릇 없음'
        else:
            key = 'ahead' if ms < 0 else 'behind'
            label = f'내 박보다 {abs(ms):.0f}ms {"앞" if ms < 0 else "뒤"}'
        habits[band] = {'count': len(values), 'ms': round(ms, 1), 'key': key, 'label': label}

    keep_key, keep_label = keep_verdict(ratio)
    even_key, even_label = even_verdict(spread)
    spots = _find_spots(rows, reference, beats_per_bar)
    tail = {'faster': '후반으로 갈수록 빨라졌어요.', 'slower': '후반으로 갈수록 느려졌어요.'}.get(
        trend_key, {'good': '빠르기를 잘 지켰어요.', 'some': '중간에 조금 흔들렸어요.',
                    'much': '빠르기가 많이 흔들렸어요.'}[keep_key])
    head = f'목표 {reference:g}에 평균 {average:.1f} BPM.' if target else f'평균 {average:.1f} BPM.'
    result.update(
        state='ok', message=f'{head} {tail}', bpm_average=round(average, 2), reference=round(reference, 2),
        reference_kind='target' if target else 'own', first_hit=onsets[0]['time'],
        last_hit=onsets[-1]['time'], curve=rows, onsets=onsets,
        band_percent=2, segments=[
            {'start': s['events'][0]['time'], 'end': s['events'][-1]['time'],
             'bpm': round(60 * s['beats'] / s['seconds'], 2)} for s in segments],
        keep={'ratio': round(ratio, 3), 'percent': round(100 * ratio), 'key': keep_key, 'label': keep_label},
        even={'ms': round(spread, 1), 'key': even_key, 'label': even_label},
        trend={'first_bpm': round(first, 2), 'last_bpm': round(last, 2), 'percent': round(change, 1),
               'key': trend_key, 'label': trend_label},
        spots=spots, habits=habits)
    return result
