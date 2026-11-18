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
        band = signal.sosfilt(sos, samples)
        energy = np.sqrt(np.mean(np.pad(band**2, (0, length*hop-len(band))).reshape(-1, hop), axis=1))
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
            hits[bar].add((tick-bounds[bar], band))
    evidence = attacks(samples, rate)
    # Leave room for a last bar ringing past the final recorded attack.
    evidence = np.pad(evidence, ((0,0),(0,round(8/FRAME))))
    soft = gaussian_filter1d(evidence, 1.5, axis=1)*3.76
    size = evidence.shape[1]
    best = np.zeros(size, dtype=np.float32)
    choices = []
    nominal = np.diff(bounds)*15/np.array([bar.get('bpm',bpm) for bar in bars])/FRAME
    for duration, length, notes in zip(nominal, np.diff(bounds), hits):
        after = np.full(size, -np.inf, dtype=np.float32)
        choice = np.zeros(size, dtype=np.int32)
        for span in np.unique(np.rint(duration*np.arange(.80, 1.231, .012)).astype(int)):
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
    points = np.maximum(0,points*(round(rate*FRAME)/rate))
    ratio = support/total
    return dict(confident=bool(ratio >= .90 and np.all(np.diff(points)>0)), matched_ratio=ratio,
                times=points.tolist(), ticks=bounds.tolist(), bpm=float(15*bounds[-1]/max(.01,points[-1]-points[0])))


def precise_alignment(score, performance):
    from backend.app.practice.compare import compare, TOO_FEW

    ticks = np.r_[0, np.cumsum([bar['ticks'] for bar in score['notation']['bars']])]
    try:
        grade = compare(score['events'], score['notation']['bpm'], performance['events'],
                        boundary_ticks=ticks)
    except ValueError as exc:
        if str(exc) != TOO_FEW:
            raise
        return dict(confident=False, method='precise')

    summary = grade['summary']
    times = np.maximum(0, grade['boundary_times'])
    # Demand tight rhythmic agreement across multiple well-represented families.
    # Sparse ornaments should neither establish confidence nor veto a good take.
    families = [row['ok']/row['notes'] for row in summary['by_family'].values()
                if row['notes'] >= max(8, summary['notes']*.05)]
    notes = grade['notes']
    span = max(1, notes[-1]['grid_tick'] - notes[0]['grid_tick'])
    coverage = (grade['coverage']['last_tick'] - grade['coverage']['first_tick']) / span
    confident = (len(families) >= 2 and max(families) >= .85
                 and sum(rate >= .55 for rate in families) >= 2
                 and summary['accuracy'] >= .50 and coverage >= .90
                 and np.all(np.diff(times) > 0) and times[0] < performance['duration'])
    return dict(confident=bool(confident), method='precise', ticks=ticks.tolist(),
                times=times.tolist(), bpm=grade['played_bpm'], matched_ratio=summary['accuracy'])
