"""Fit a monotone bar clock to drum transients without separating the mix."""
import xml.etree.ElementTree as ET
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d

from backend.app.practice.compare import FAMILIES

FRAME = .01
BANDS = ((35, 150), (170, 3300), (4100, 9500))


def with_bar_lengths(score, xml):
    """Older snapshots carry meter changes only in the rendered score."""
    notation = score['notation']
    if not notation.get('bars'):
        beats, unit = 4, 4
        bars = []
        for measure in ET.fromstring(xml).findall('part/measure'):
            meter = measure.find('attributes/time')
            if meter is not None:
                beats, unit = int(meter.findtext('beats')), int(meter.findtext('beat-type'))
            bars.append(dict(ticks=beats*16/unit, bpm=notation['bpm']))
        notation['bars'] = bars
    return score


def attacks(samples, rate):
    """Band-limited energy rises, with one evidence peak per attack and band."""
    hop = round(rate * FRAME)
    length = (len(samples) + hop - 1) // hop
    peaks = []
    for low, high in BANDS:
        sos = signal.butter(2, [low, high], btype='bandpass', fs=rate, output='sos')
        # A stretch at a time, carrying the filter on: ten minutes at once do not fit in a browser.
        state, energy = np.zeros((len(sos), 2)), np.zeros(length)
        for first in range(0, length, 1000):
            band, state = signal.sosfilt(sos, samples[first*hop:(first+1000)*hop], zi=state)
            stretch = np.pad(band**2, (0, -len(band) % hop)).reshape(-1, hop)
            energy[first:first+len(stretch)] = np.sqrt(np.mean(stretch, axis=1))
        rise = np.maximum(0, energy - np.r_[0., energy[:-1]])
        level = max(1e-6, np.percentile(rise, 98), rise.max()*.06, np.percentile(energy,95)*.32)
        indices = signal.find_peaks(np.r_[0, rise, 0], height=level*.16, distance=4,
                                    prominence=level*.13)[0]-1
        baseline = np.minimum(energy[np.maximum(indices-2,0)],energy[np.maximum(indices-3,0)])
        indices = indices[energy[indices] > 1.55*baseline+1e-6]
        evidence = np.zeros(length, dtype=np.float32)
        evidence[indices] = np.minimum(1., rise[indices]/(level*.55))
        peaks.append(evidence)
    return np.array(peaks)


def align(score, samples, rate):
    return _fit_attacks(score, attacks(samples, rate), round(rate*FRAME)/rate)


def _fit_attacks(score, evidence, frame_seconds, *, include_unpitched=False, wide=False):
    notation = score['notation']
    bpm = notation['bpm']
    bars = notation.get('bars')
    if not bars:
        beats, unit = map(int, notation.get('time_signature','4/4').split('/'))
        bars = [dict(ticks=beats*16/unit, bpm=bpm)]*notation['measure_count']
    bounds = np.r_[0, np.cumsum([bar['ticks'] for bar in bars])]
    hits = [set() for _ in bars]
    for note in score['events']:
        tick = note['grid_tick'] + (note.get('subtick') or 0)/2
        bar = np.searchsorted(bounds, tick, side='right')-1
        if 0 <= bar < len(bars):
            family = FAMILIES.get(note['instrument'])
            band = 0 if family == 'kick' else 1 if family in ('snare','tom') else 2
            if family or not include_unpitched:
                hits[bar].add((tick-bounds[bar], band))
            if include_unpitched:
                hits[bar].add((tick-bounds[bar], 3))
    # Leave room for a last bar ringing past the final recorded attack.
    evidence = np.pad(evidence, ((0,0),(0,round(8/FRAME))))
    soft = gaussian_filter1d(evidence, 1.5, axis=1)*3.76
    size = evidence.shape[1]
    best = np.zeros(size, dtype=np.float32)
    choices = []
    nominal = np.diff(bounds)*15/np.array([bar.get('bpm',bpm) for bar in bars])/FRAME
    scales = np.arange(.62, 1.65, .012) if wide else np.arange(.80, 1.231, .012)
    for duration, length, notes in zip(nominal, np.diff(bounds), hits):
        after = np.full(size, -np.inf, dtype=np.float32)
        choice = np.zeros(size, dtype=np.int32)
        for span in np.unique(np.rint(duration*scales).astype(int)):
            if not 0 < span < size:
                continue
            candidate = best[:-span].copy()
            for tick, band in notes:
                offset = min(span, round(span*tick/length))
                candidate += soft[band,offset:offset+len(candidate)]
            candidate -= .02*abs(span/duration-1)
            improved = candidate > after[span:]
            np.copyto(after[span:], candidate, where=improved)
            choice[span:][improved] = span
        choices.append(choice)
        best = after
        if not np.isfinite(best).any():
            return dict(confident=False)
    end = int(best.argmax())
    frames = [end]
    for choice in reversed(choices):
        end -= choice[end]
        frames.append(end)
    frames = np.array(frames[::-1], dtype=float)
    # Refine bar lines from nearby matched attacks. Borrow the nearest tempo
    # across empty bars, whose duration cannot be observed directly.
    lines, support, total = {}, 0, 0
    for i, notes in enumerate(hits):
        x, y = [], []
        for tick, band in sorted(notes):
            center = round(frames[i]+tick*(frames[i+1]-frames[i])/(bounds[i+1]-bounds[i]))
            lo, hi = max(0, center-4), min(size, center+5)
            peak = lo + np.argmax(evidence[band,lo:hi])
            if evidence[band,peak] >= .34:
                x.append(tick)
                y.append(peak)
        total += len(notes)
        support += len(x)
        if len(set(x)) >= 2 and np.ptp(x) >= (bounds[i+1]-bounds[i])*.25:
            slope, origin = np.polyfit(x,y,1)
            lines[i] = (origin, origin+slope*(bounds[i+1]-bounds[i]))
    if not lines or total < 12:
        return dict(confident=False)
    anchors = {}
    for i,(a,b) in lines.items():
        anchors.setdefault(i,[]).append(a)
        anchors.setdefault(i+1,[]).append(b)
    indices = sorted(anchors)
    seconds = np.r_[0, np.cumsum(nominal)]
    points = np.interp(seconds, seconds[indices], [np.mean(anchors[i]) for i in indices])
    for i, section in [(indices[0],slice(0,indices[0])),(indices[-1],slice(indices[-1]+1,None))]:
        neighbor = indices[1] if i==indices[0] else indices[-2]
        points[section] = points[i]+(seconds[section]-seconds[i])*(points[neighbor]-points[i])/(seconds[neighbor]-seconds[i])
    points = np.maximum(0,points*frame_seconds)
    ratio = support/total
    return dict(confident=bool(ratio >= .90 and np.all(np.diff(points)>0)), matched_ratio=ratio,
                times=points.tolist(), ticks=bounds.tolist(), bpm=float(15*bounds[-1]/max(.01,points[-1]-points[0])))


def _nearby(query, sorted_times, tolerance):
    if not len(sorted_times):
        return np.zeros(len(query), dtype=bool)
    i = np.searchsorted(sorted_times, query)
    left = sorted_times[np.maximum(0, i - 1)]
    right = sorted_times[np.minimum(i, len(sorted_times) - 1)]
    return np.minimum(abs(query - left), abs(query - right)) <= tolerance


def _clock_evidence(score, performance, ticks, times):
    # A drummer can trigger several instrument labels at the same instant.
    # Check rhythmic coverage once per distinct tick, then require agreement
    # from two instrument families to distinguish grooves with a common pulse.
    positions, onsets = {}, {}
    for note in score['events']:
        family = FAMILIES.get(note['instrument'])
        if family:
            positions.setdefault(family, []).append(note['grid_tick'] + (note.get('subtick') or 0)/2)
    for note in performance['events']:
        family = FAMILIES.get(note['instrument'])
        if family:
            onsets.setdefault(family, []).append(note['onset'])

    rates = []
    family_hits = total_notes = 0
    for family, notes in positions.items():
        distinct = np.unique(notes)
        expected = np.interp(distinct, ticks, times)
        hits = _nearby(expected, np.sort(onsets.get(family, [])), .030)
        family_hits += hits.sum()
        total_notes += len(distinct)
        if len(distinct) >= 4:
            rates.append(hits.mean())
    if len(rates) < 2 or not onsets:
        return 0., 0., 0., 0., 0.
    distinct = np.unique([note['grid_tick'] + (note.get('subtick') or 0)/2 for note in score['events']])
    observed = np.unique([note['onset'] for note in performance['events']])
    hits = _nearby(np.interp(distinct, ticks, times), observed, .030)
    total = np.histogram(distinct, ticks)[0]
    matched = np.histogram(distinct[hits], ticks)[0]
    occupied = total > 0
    coverage = np.ptp(distinct[hits])/max(1., np.ptp(distinct)) if hits.any() else 0.
    return (float(np.mean(sorted(rates)[-2:])), float(hits.mean()),
            float(np.mean(matched[occupied]/total[occupied])), float(coverage), float(family_hits/total_notes))


def precise_alignment(score, performance):
    from backend.app.practice.compare import compare, TOO_FEW

    ticks = np.r_[0, np.cumsum([bar['ticks'] for bar in score['notation']['bars']])]
    try:
        grade = compare(score['events'], score['notation']['bpm'], performance['events'],
                        boundary_ticks=ticks)
    except ValueError as exc:
        if str(exc) != TOO_FEW:
            raise
        return dict(confident=False, method='precise', confidence_score=0.)

    clocks = [np.maximum(0, grade['boundary_times'])]
    # Fit a second clock to the transcribed onsets, anchored by the written
    # meter and tempo. This also bridges rests where a local beat fit can slip.
    evidence = np.zeros((4, max(1, int(performance['duration']/FRAME)+2)), dtype=np.float32)
    for note in performance['events']:
        family = FAMILIES.get(note['instrument'])
        frame = round(note['onset']/FRAME)
        if 0 <= frame < evidence.shape[1]:
            evidence[3, frame] = 1.
            if family:
                band = 0 if family == 'kick' else 1 if family in ('snare', 'tom') else 2
                evidence[band, frame] = 1.
    fitted = _fit_attacks(score, evidence, FRAME, include_unpitched=True)
    if 'times' in fitted:
        clocks.append(np.array(fitted['times']))
    best = dict(confident=False, method='precise', confidence_score=0.)
    for times in clocks:
        if not np.all(np.diff(times) > 0) or times[0] >= performance['duration']:
            continue
        families, rhythm, bars, coverage, ratio = _clock_evidence(score, performance, ticks, times)
        confidence = min(families, (families * rhythm * bars) ** (1/3))
        accepted = confidence >= .80 and coverage >= .90
        if (accepted, confidence) > (best['confident'], best['confidence_score']):
            best = dict(confident=accepted, method='precise', ticks=ticks.tolist(),
                        times=times.tolist(), bpm=float(15*ticks[-1]/(times[-1]-times[0])),
                        matched_ratio=ratio, coverage=coverage, confidence_score=confidence,
                        family_agreement=families, rhythm_agreement=rhythm, bar_agreement=bars)
    return best


def reconcile_alignment(fast, precise):
    """A substantial bar-line disagreement makes the precise fallback ambiguous."""
    if precise['confident'] and 'times' in fast:
        times = np.asarray(precise['times'])
        # Use the local half-beat as the tolerance at each boundary.
        seconds_per_tick = np.diff(times) / np.diff(precise['ticks'])
        tolerance = 2 * np.r_[seconds_per_tick, seconds_per_tick[-1]]
        if np.any(abs(np.asarray(fast['times']) - times) > tolerance):
            return dict(precise, confident=False)
    return precise


def tempo_risk(score, clock):
    """Compare each observed bar to its own written duration, including meter changes."""
    if 'times' not in clock:
        return False
    notation = score['notation']
    bpms = [bar.get('bpm', notation['bpm']) for bar in notation.get('bars', [])]
    written = 15 * np.diff(clock['ticks']) / (bpms or notation['bpm'])
    observed = np.diff(clock['times'])
    if np.any(observed <= 0):
        return True
    ratio = written.sum() / observed.sum()
    local = written / observed
    abrupt = np.any(abs(np.diff(np.log(local))) > .04)
    return abs(ratio - 1) > .15 or (abs(ratio - 1) > .08 and abrupt)


def needs_precise(score, fast):
    return not fast['confident'] or tempo_risk(score, fast)


def verify_recording(score, samples, rate, fast, precise):
    if not precise['confident']:
        return precise
    if not (tempo_risk(score, fast) or tempo_risk(score, precise)):
        return reconcile_alignment(fast, precise)
    # The narrow search can run out of allowed bar lengths. Only retry a weak
    # acoustic map. A disagreement between two confident clocks is terminal.
    if not fast['confident']:
        fast = _fit_attacks(score, attacks(samples, rate), round(rate*FRAME)/rate, wide=True)
    if 'times' not in fast or np.any(abs(np.subtract(fast['times'], precise['times'])) > .045):
        return dict(precise, confident=False)
    return precise
