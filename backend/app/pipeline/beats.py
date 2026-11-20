from backend.app import runtime
import json
import math


def track(path, events=None, method=None):
    import numpy as np
    import soundfile as sf
    audio, sr = sf.read(path, dtype='float32', always_2d=True)
    audio = audio.mean(axis=1)
    config = json.loads((runtime.ROOT / 'docs/runtime-config.json').read_text(encoding='utf-8'))
    warning = None
    method = method or config['beat_tracker']
    if method == 'beat-this':
        try:
            import torch
            from beat_this.inference import Audio2Beats
            beats, downbeats = Audio2Beats(checkpoint_path='final0', device=runtime.device(), dbn=False)(torch.from_numpy(audio), sr)
            intervals = np.diff(beats)
            bpm = float(60/np.median(intervals)) if len(intervals) else 120.0
            return {'bpm': bpm, 'first_beat': float(downbeats[0]) if len(downbeats) else 0.0, 'beats': list(map(float,beats)), 'tracker': 'beat-this', 'manual_first_beat': False}
        except Exception:
            warning = 'beat-this failed; librosa fallback, set first downbeat manually'
    import librosa
    if len(audio) < sr or float(np.max(np.abs(audio), initial=0)) < 1e-7:
        bpm, beats = 120.0, []
    else:
        tempo, frames = librosa.beat.beat_track(y=audio, sr=sr, trim=False)
        bpm = float(np.asarray(tempo).ravel()[0])
        beats = librosa.frames_to_time(frames, sr=sr).tolist()
    if not math.isfinite(bpm) or bpm <= 0:
        bpm = 120.0
    if method in ('drum-grid', 'drum-refine') and events:
        return drum_grid(events, len(audio)/sr, bpm, audio=audio, sr=sr,
                         allow_octaves=method == 'drum-grid')
    return {'bpm': bpm, 'first_beat': 0.0, 'beats': beats, 'tracker': 'librosa',
            'manual_first_beat': True, 'warning': warning or config.get('beat_fallback_reason')}


def performance_window(events, duration, audio=None, sr=None):
    """Span from the first to the last real playing passage.

    Passages are separated by >=3s without kit attacks. A short isolated burst
    at either end (a logo sting, a stick click) is left out, but a drum break in
    the middle of a song stays inside the span and is notated as rest bars, so
    a song with a long break is no longer cut down to its longest passage.
    Raw events, including weak hits, remain intact for analysis and evaluation.
    """
    return _passage_window(_audible_attacks(events, audio, sr), duration)


def _audible_attacks(events, audio, sr):
    from backend.app.notation.instruments import INSTRUMENTS
    times = sorted(e['onset'] for e in events if e['instrument'] in INSTRUMENTS)
    if audio is not None:
        import numpy as np
        rms = float(np.sqrt(np.mean(audio**2))) if len(audio) else 0.
        def audible(t):
            window = audio[max(0,int((t-.01)*sr)):int((t+.02)*sr)]
            return len(window) and float(np.sqrt(np.mean(window**2))) >= max(1e-5, .01*rms)
        times = [t for t in times if audible(t)]
    return times


def _passage_window(times, duration):
    if not times:
        return 0., duration
    passages, start, last, count = [], times[0], times[0], 1
    for t in times[1:]:
        if t-last >= 3.:
            passages.append((start, last, count))
            start, count = t, 0
        last = t
        count += 1
    passages.append((start, last, count))
    # Real playing lasts a few bars; a sting or count-in click does not.
    real = [span for span in passages if span[1]-span[0] >= 4. and span[2] >= 12]
    if not real:
        longest = max(passages, key=lambda span: span[1]-span[0])
        return longest[0], longest[1]
    return real[0][0], real[-1][1]


def _sparse_intro_start(attacks, start, period, phase):
    # Work backwards from established playing. Break at an unrelated phrase
    # or a long silence. Within each phrase, chords vote as one attack.
    import numpy as np
    earlier = np.asarray([t for t in attacks if t < start])
    if not len(earlier):
        return start
    phrases = np.split(earlier, np.flatnonzero(np.diff(earlier) >= 3.) + 1)
    grid = period / 2
    boundary = start
    first = last = None
    count = 0
    for phrase in reversed(phrases):
        if boundary - phrase[-1] > 8 * period + .05:
            break
        onsets = phrase[np.r_[True, np.diff(phrase) > .05]]
        distance = np.abs((onsets - phase + grid/2) % grid - grid/2)
        aligned = onsets[distance <= min(.05, grid/5)]
        if len(aligned) < .75 * len(onsets):
            break
        if last is None:
            last = aligned[-1]
        first = aligned[0]
        count += len(aligned)
        boundary = phrase[0]
    if count >= 6 and last - first >= 8 * period:
        return float(first)
    return start


def drum_grid(events, duration, seed_bpm, *, audio=None, sr=None, allow_octaves=True):
    """Refine a beat autocorrelation seed with raw drum attacks and backbeats.

    No reference, filename, score or song-specific tempo is consulted. Half and
    double candidates are tested at the same objective, without forgiving them
    in evaluation. Crash attacks resolve the remaining half-bar ambiguity.
    """
    import numpy as np
    from scipy.optimize import minimize_scalar
    from backend.app.notation.instruments import BASIC
    attacks = _audible_attacks(events, audio, sr)
    start, end = _passage_window(attacks, duration)
    playing = [e for e in events if start <= e['onset'] <= end]
    basic = [e for e in playing if e['instrument'] in BASIC]
    if len(basic) < 8:
        return {'bpm': seed_bpm, 'first_beat': 0., 'beats': [],
                'tracker': 'drum-grid-insufficient', 'manual_first_beat': True}
    times = np.array([e['onset'] for e in basic])
    labels = np.array([BASIC[e['instrument']] for e in basic])
    # Autocorrelation of the attack train gives candidates independent of the
    # mixture's harmonic energy. The librosa candidate is retained as a prior.
    train = np.zeros(max(1, int(duration*100)+1))
    np.add.at(train, np.minimum((times*100).astype(int), len(train)-1), 1.)
    from scipy.signal import correlate, find_peaks
    ac = correlate(train, train, mode='full', method='fft')[len(train)-1:]
    peaks, _ = find_peaks(ac[25:151])
    top = sorted(peaks+25, key=lambda i: ac[i], reverse=True)[:3]
    seeds = [seed_bpm, seed_bpm/2, seed_bpm*2] + [6000/i for i in top]
    if not allow_octaves:
        seeds = [seed_bpm]
    candidates = []
    for seed in seeds:
        if not 40 <= seed <= 240:
            continue
        def alignment(bpm):
            return abs(np.mean(np.exp(2j*np.pi*times/(30/bpm))))
        grid = np.linspace(seed*.98, seed*1.02, 101)
        coarse = max(grid, key=alignment)
        fit = minimize_scalar(lambda b: -alignment(b), bounds=(coarse-.06, coarse+.06), method='bounded')
        bpm = float(fit.x)
        period = 60/bpm
        phase0 = float(np.angle(np.mean(np.exp(2j*np.pi*times/(period/2))))/(2*np.pi)*(period/2))
        phases = phase0 + np.arange(8)*period/2
        def backbeat(phase):
            beat = (times-phase)/period
            snare = labels == 'snare'
            kick = labels == 'kick'
            s = np.mean(-np.cos(np.pi*beat[snare])) if snare.any() else 0.
            k = np.mean(np.cos(np.pi*beat[kick])) if kick.any() else 0.
            # Quarter-beat alignment penalizes half tempo's offbeat backbeats.
            q = np.mean(np.cos(2*np.pi*beat[snare])) if snare.any() else 0.
            return float(.45*s + .20*k + .35*q)
        phase = max(phases, key=backbeat)
        quality = .55*alignment(bpm) + .45*backbeat(phase)
        candidates.append({'bpm': bpm, 'phase': float(phase), 'score': float(quality)})
    if not candidates:
        return {'bpm':seed_bpm, 'first_beat':0., 'beats':[],
                'tracker':'drum-grid-outside-search', 'manual_first_beat':True,
                'warning':'Tempo seed is outside the refinement search; set the grid manually'}
    best = max(candidates, key=lambda c:c['score'])
    bpm, phase = best['bpm'], best['phase']
    period, bar = 60/bpm, 240/bpm
    # A short opening passage can join a logo and a count even without a
    # three-second gap between them. Compare its periodicity to the whole song;
    # never match a channel fingerprint, a filename, or reference notation.
    kit_times = sorted(e['onset'] for e in playing)
    boundary = next((i for i in range(1,len(kit_times)) if kit_times[i]-kit_times[i-1]>=3.),None)
    opening_removed = False
    if boundary is not None and kit_times[boundary-1]-kit_times[0] <= 4*bar:
        cut = kit_times[boundary]
        early = times[times<cut]; later = times[times>=cut]
        coherence = lambda t: float(abs(np.mean(np.exp(2j*np.pi*t/(period/2))))) if len(t) else 0.
        if len(early)>=8 and len(later)>=32 and coherence(early)<.35 and coherence(later)>=.60:
            start = cut
            playing = [e for e in events if start<=e['onset']<=end]
            opening_removed = True
    crashes = [e['onset'] for e in playing if e['instrument'] in ('crash','china','splash')]
    anchor = min(crashes) if crashes else next((e['onset'] for e in playing if e['instrument']=='kick'), start)
    phases = [phase % bar, (phase+2*period) % bar]
    # All crash arrivals vote on the bar cycle rather than the first crash.
    phase = max(phases, key=lambda p:float(np.mean(np.cos(2*np.pi*(np.asarray(crashes)-p)/bar)))) if crashes else min(phases, key=lambda p:abs((anchor-p+bar/2)%bar-bar/2))
    if not opening_removed:
        intro = _sparse_intro_start(attacks, start, period, phase)
        if intro < start:
            # A model onset can precede its audible chord mate by a few frames.
            start = min((e['onset'] for e in events
                         if intro - min(.05, period/8) <= e['onset'] <= intro), default=intro)
    first = phase + math.floor((start-phase+.05)/bar)*bar
    # Clamping a negative value to zero would silently move the bar line; step one bar forward instead.
    while first < 0.:
        first += bar
    return {'bpm': bpm, 'first_beat': first, 'beats': np.arange(first, end+period/2, period).tolist(),
            'tracker': 'drum-grid' if allow_octaves else 'drum-refine', 'manual_first_beat': False,
            'performance_start': start, 'performance_end': min(duration,end+period/4),
            'opening_removed': opening_removed, 'bar_phase_policy': 'whole_performance_crash_cycle',
            'phase_anchor': anchor, 'candidates': candidates,
            'warning': 'Heuristic downbeat; review pickup and long silent passages manually'}
