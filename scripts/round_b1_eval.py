"""ROUND-B1 gates for the tempo engines: python scripts/round_b1_eval.py dev|holdout|dev2|confirm2.

Recordings come from E-GMD (read only). Tempo truth is the BPM in the file name,
onset truth the MIDI beside it; changing tempo is made by resampling.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.practice import tempo  # noqa: E402

DATA = Path('C:/Project/drumscribe/evaluation/datasets/egmd')
FRESH = DATA.parent / 'finetune'  # ADD-B material: dev2 and confirm2
OUTPUT = ROOT / 'var/qa/round-b1'
SR = 44100


def split(path):
    name = path.stem.rsplit('_', 1)[0]  # performance without the kit number
    return 'holdout' if int(hashlib.sha256(('B1:' + name).encode()).hexdigest()[-1], 16) % 2 else 'dev'


def fresh(part, data=FRESH, used=DATA):
    """ADD-B selection: one kit per 4/4 beat performance of 30 s or more.

    Performances already in the E-GMD evaluation folder are left out.
    """
    def performance(path):
        return f"{path.parts[-3]}/{path.parts[-2]}/{path.stem.rsplit('_', 1)[0]}"

    def digest(text):
        return hashlib.sha256(('B1B:' + text).encode()).hexdigest()

    seen = {performance(p) for p in used.glob('audio/*/*/*.wav')}
    odd = 1 if part == 'confirm2' else 0
    kits = {}
    for path in (data / 'audio').glob('*/*/*.wav'):
        name = performance(path)
        if name in seen or int(digest(name)[-1], 16) % 2 != odd:
            continue
        if '_beat_' in path.name and '_4-4_' in path.name and sf.info(path).duration >= 30:
            kits.setdefault(name, []).append(path)
    return [min(paths, key=lambda p: digest(p.name)) for _, paths in sorted(kits.items())]


def recordings(part, data):
    """[(audio, midi)] of one part."""
    if part.endswith('2'):
        paths, root = fresh(part, data), data
    else:
        paths, root = [p for p in sorted(data.glob('audio/*/*/*.wav'))
                       if split(p) == part and sf.info(p).duration >= 30], data
    return [(p, root / 'midi' / p.relative_to(root / 'audio').with_suffix('.midi')) for p in paths]


def engine_stamp():
    """Changes whenever an engine or the scoring does, so saved rows are redone."""
    files = ('backend/app/practice/tempo.py', 'frontend/tempo-follow.mjs', 'frontend/live-engine.mjs',
             'scripts/round_b1_eval.py', 'scripts/round_b1_live.mjs')
    return hashlib.sha256(b''.join((ROOT / f).read_bytes() for f in files)).hexdigest()[:12]


def saved_evaluate(job):
    """One recording, kept on disk as soon as it is done."""
    target = job[-1]
    if target.exists():
        return json.loads(target.read_text(encoding='utf-8'))
    row = evaluate(job[:-1])
    part = target.with_suffix('.tmp')
    part.write_text(json.dumps(row, default=lambda v: v.item()), encoding='utf-8')
    part.replace(target)
    return row


# ---------------------------------------------------------------- synthesis

def _voice(name, sr, rng):
    t = np.arange(int(.16 * sr)) / sr
    noise = rng.standard_normal(len(t))
    if name == 'kick':
        return .9 * np.sin(2 * np.pi * (55 * t + 3 * (1 - np.exp(-t * 30)))) * np.exp(-t * 28)
    if name == 'snare':
        return (.35 * noise + .4 * np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 32)
    return .25 * np.diff(noise, prepend=0) * np.exp(-t * 90)


def kit(hits, sr=SR, seed=1, tail=1.0):
    """Audio for [(seconds, 'kick'|'snare'|'hat')]."""
    rng = np.random.default_rng(seed)
    audio = np.zeros(int((max(t for t, _ in hits) + tail) * sr), np.float32)
    for at, name in hits:
        voice = _voice(name, sr, rng)
        start = int(round(at * sr))
        audio[start:start + len(voice)] += voice[:len(audio) - start]
    return audio * .5


def groove(beat_times, per_beat=2, jitter=0.0, seed=1):
    """Kick/snare on the beats, hi-hat on every subdivision."""
    rng = np.random.default_rng(seed)
    hits = []
    for beat in range(len(beat_times) - 1):
        for part in range(per_beat):
            at = beat_times[beat] + (beat_times[beat + 1] - beat_times[beat]) * part / per_beat
            at += jitter * rng.standard_normal()
            hits.append((at, 'hat'))
            if not part:
                hits.append((at, 'kick' if beat % 2 == 0 else 'snare'))
    return hits


def stick(sr=SR):
    t = np.arange(int(.025 * sr)) / sr
    return np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 260)


# Count-in styles: spacing in beats and the extra rest before the entry.
COUNT_STYLES = {'same': (1, 0), 'faster': (1 / 1.15, 0), 'slower': (1 / .85, 0), 'eighths': (.5, 0), 'gap': (1, 1)}


def add_count(audio, sr, beat, entry, count, style, voice, seed=1):
    """Put `count` hi-hat or stick hits before the entry at `entry` seconds.

    Returns the audio and the entry time in it.
    """
    spacing, rest = COUNT_STYLES[style]
    times = [entry - beat * (rest + spacing * k) for k in range(count, 0, -1)]
    pad = int(max(0, .3 - min(times, default=entry)) * sr)
    out = np.concatenate((np.zeros(pad, np.float32), audio))
    rng = np.random.default_rng(seed)
    sound = stick(sr) if voice == 'stick' else _voice('hat', sr, rng)
    sound = (sound * .25 * np.abs(audio).max() / np.abs(sound).max()).astype(np.float32)
    for at in times:
        start = int(round(at * sr)) + pad
        out[start:start + len(sound)] += sound[:len(out) - start]
    return out, entry + pad / sr


def midi_entry(midi):
    """(first non-hat stroke, number of hat-only strokes before it)."""
    notes = sorted((n.start, n.pitch) for i in midi.instruments for n in i.notes)
    hats = {22, 26, 42, 44, 46}
    entry = next(t for t, pitch in notes if pitch not in hats)
    before = [t for t, pitch in notes if t < entry - .06]
    return entry, sum(1 for i, t in enumerate(before) if not i or t - before[i - 1] > .03)


def warp(audio, sr, bpm, rate):
    """Resample so that the pace at source beat b is rate(b) times the original."""
    source = np.arange(len(audio)) / sr
    speed = rate(source * bpm / 60)
    output = np.concatenate(([0], np.cumsum(1 / speed[:-1]))) / sr
    grid = np.arange(int(output[-1] * sr)) / sr
    at = np.interp(grid, output, source)
    warped = np.interp(at, source, audio).astype(np.float32)

    def truth(when):
        return bpm * rate(np.interp(when, grid, at) * bpm / 60)

    return warped, truth, lambda t: float(np.interp(t, source, output))


def curves(beats):
    start = round(beats * .35)

    def bump(sign):
        return lambda b: 1 + sign * .06 * np.clip(np.minimum((b - start + 2) / 2, (start + 18 - b) / 2), 0, 1)

    return {'bump_fast': bump(1), 'bump_slow': bump(-1),
            'drift': lambda b: .96 + .08 * np.clip(b / beats, 0, 1)}, start


# ---------------------------------------------------------------- live replay

def replay(audio, targets, folder, tag):
    """Traces [(time, bpm, state, resting)] per target; 1 s of silence first."""
    pcm, manifest, out = (folder / f'{tag}.{ext}' for ext in ('f32', 'json', 'out'))
    np.concatenate((np.zeros(SR, np.float32), audio)).astype('<f4').tofile(pcm)
    manifest.write_text(json.dumps({'pcm': str(pcm), 'rate': SR, 'runs': targets}))
    subprocess.run(['node', str(ROOT / 'scripts/round_b1_live.mjs'), str(manifest), str(out)], check=True)
    traces = json.loads(out.read_text())
    for file in (pcm, manifest, out):
        file.unlink()
    return [[(t - 1, bpm, state, resting) for t, bpm, state, resting in trace] for trace in traces]


def live_errors(trace, truth, first, last, bpm):
    start = first + 8 * 60 / bpm
    return [abs(value - float(truth(t))) if value else 99.0
            for t, value, _, resting in trace if start <= t <= last and not resting]


def wrong_word(trace, first, last):
    states = [state for t, _, state, resting in trace
              if first <= t <= last and not resting and state not in ('waiting', 'measuring')]
    return [bool(re.search('fast|slow', state)) for state in states]


# ---------------------------------------------------------------- one recording

def evaluate(job):
    number, path, midi_path, folder = job
    import pretty_midi
    bpm = float(re.match(r'\d+_[^_]+_(\d+)_', path.name)[1])
    audio, sr = sf.read(path, dtype='float32', always_2d=True)
    audio = audio.mean(axis=1)
    assert sr == SR
    midi = pretty_midi.PrettyMIDI(str(midi_path))
    notes = sorted(n.start for i in midi.instruments for n in i.notes)
    entry, hats = midi_entry(midi)
    name = f'{path.parts[-3]}/{path.stem}' if 'finetune' not in path.parts else \
        f'{path.parts[-3]}/{path.parts[-2]}/{path.stem}'
    tag = hashlib.sha256(name.encode()).hexdigest()[:10]
    seed = int(tag[:8], 16)
    row = {'file': name, 'bpm': bpm, 'seconds': len(audio) / sr}

    events = tempo.detect(audio, sr)
    given = tempo.analyze_events(events, len(audio) / sr, bpm)
    alone = tempo.analyze_events(events, len(audio) / sr)
    row['average'] = given.get('bpm_average', 0)
    row['auto'] = alone.get('bpm_average', 0)
    factor = min((.5, 1, 2), key=lambda f: abs(np.log(max(row['auto'], 1) * f / bpm)))
    row['multiple_ok'] = abs(row['auto'] / bpm - 1) < .05
    fixed = alone if factor == 1 else tempo.analyze_events(events, len(audio) / sr, beat_factor=factor)
    row['auto_fixed'] = fixed.get('bpm_average', 0)
    row['first_error'] = given.get('first_hit', 99) - entry
    row['plain_count'] = given['count_in']['count']
    row['steady_spots'] = len(given.get('spots', []))
    row['even_ms'] = given.get('even', {}).get('ms')
    row['keep'] = given.get('keep', {}).get('percent')

    # T6: something in front of the recording.
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    lead = []
    silence = np.zeros(int(rng.uniform(0, 5) * sr), np.float32)
    noise = (.004 * rng.standard_normal(int(rng.uniform(2, 5) * sr))).astype(np.float32)
    for at in rng.uniform(.2, len(noise) / sr - .8, 3):  # talk-like bursts
        t = np.arange(int(.3 * sr)) / sr
        voice = sum(np.sin(2 * np.pi * 180 * k * t) / k for k in range(1, 12)) * np.sin(np.pi * t / .3)
        noise[int(at * sr):int(at * sr) + len(t)] += (.03 * voice).astype(np.float32)
    count = np.zeros(max(int(.3 * sr), int((5 * beat - notes[0]) * sr)), np.float32)
    t = np.arange(int(.025 * sr)) / sr
    click = .2 * float(np.abs(audio).max()) * np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 260)
    if int(3.5 * beat * sr) > len(count):  # the recording's own lead is longer than the count
        count = np.zeros(int(3.5 * beat * sr) + len(click), np.float32)
    for k in range(4):
        start = int((k + .5) * beat * sr)
        count[start:start + len(click)] += click[:len(count) - start].astype(np.float32)
    # The last click lands half a beat plus the recording's own lead before beat 4.
    for label, prefix in (('silence', silence), ('noise', noise), ('count', count)):
        found = tempo.analyze(np.concatenate((prefix, audio)), sr, bpm)
        lead.append({'kind': label, 'change': abs(found.get('bpm_average', 0) / max(row['average'], 1) - 1),
                     'first_error': found.get('first_hit', 99) - len(prefix) / sr - entry})
    row['lead'] = lead

    # C1-C3 on the first 30 s: hi-hat or stick count-ins, and a hats-only opening.
    voice = 'stick' if number % 2 else 'hat'
    clip = audio[:30 * sr]

    def verdicts(result):
        return [result.get(key, {}).get('key') for key in ('keep', 'even', 'trend')]

    plain = tempo.analyze(clip, sr, bpm)
    cases = []
    for index, count in enumerate((0, 1, 2, 4, 8)):
        style = list(COUNT_STYLES)[(number + index) % 5]
        counted, at = add_count(clip, sr, beat, entry, count, style, voice, seed + index)
        result = tempo.analyze(counted, sr, bpm)
        want = count + hats if count + hats <= 8 else 0
        cases.append({'count': count, 'style': style, 'voice': voice, 'want': want,
                      'got': result['count_in']['count'],
                      'start_error': (result.get('first_hit') or 99) - (at if want else result.get('first_hit') or 0),
                      'change': abs(result.get('bpm_average', 0) / max(plain.get('bpm_average', 0), 1) - 1),
                      'same_words': verdicts(result) == verdicts(plain)})
    row['counts'] = cases
    # Four bars of hi-hat alone before the drums must stay part of the playing.
    opened, at = add_count(clip, sr, beat, entry, 16, 'same', 'hat', seed)
    result = tempo.analyze(opened, sr, bpm)
    row['hat_opening'] = result['count_in']['count'] == 0 and abs(result.get('first_hit', 99) - (at - 16 * beat)) <= .05

    # C5: the realtime view with a count-in.
    live_counts = []
    for index, (count, style) in enumerate(((4, ('faster', 'slower', 'same')[number % 3]), (8, 'eighths'))):
        counted, at = add_count(audio, sr, beat, entry, count, style, voice, seed + 9)
        trace = replay(counted, [bpm], folder, tag)[0]
        early = sum(1 for t, _, state, _ in trace if t < at - .02 and re.search('fast|slow', state))
        last = notes[-1] + at - entry
        live_counts.append({'early_words': early, 'errors': live_errors(trace, lambda _: bpm, at, last, bpm),
                            'wrong': wrong_word(trace, at, last)})
    row['live_counts'] = live_counts

    # T3, T4: known tempo curves.
    total = len(audio) / sr * bpm / 60
    shapes, start = curves(total)
    errors, found = [], []
    live = []
    for label, rate in shapes.items():
        warped, truth, moved = warp(audio, sr, bpm, rate)
        result = tempo.analyze(warped, sr, bpm)
        errors += [abs(r['bpm'] / float(truth(r['time'])) - 1) for r in result.get('curve', [])] or [1.0]
        if label.startswith('bump'):
            a, b = moved(start * beat), moved((start + 16) * beat)
            want = 'fast' if label == 'bump_fast' else 'slow'
            found.append(any(s['direction'] == want and min(s['end'], b) - max(s['start'], a) >= 4 * beat
                             for s in result.get('spots', [])))
        trace = replay(warped, [bpm], folder, tag)[0]
        live += live_errors(trace, truth, moved(notes[0]), moved(notes[-1]), bpm)
    row.update(curve_errors=errors, bumps=found, live_varying=live)

    # R1, R2 on the recording as played.
    targets = {'as_played': bpm, 'x0.75': bpm * .75, 'x1.3': bpm * 1.3, 'none': None}
    traces = dict(zip(targets, replay(audio, list(targets.values()), folder, tag)))
    row['live'] = {key: live_errors(trace, lambda _: bpm, notes[0], notes[-1], bpm) for key, trace in traces.items()}
    row['wrong_word'] = wrong_word(traces['as_played'], notes[0], notes[-1])
    step_beat = round(total * .5)
    warped, truth, moved = warp(audio, sr, bpm, lambda b: np.where(b < step_beat, 1.0, 1.05))
    trace = replay(warped, [bpm], folder, tag)[0]
    step = moved(step_beat * beat)
    told = [t - step for t, _, state, _ in trace if t >= step and 'fast' in state]
    row['step_beats'] = told[0] / (beat / 1.05) if told else None
    return row


# ---------------------------------------------------------------- synthetic

def synthetic():
    out = {}
    jitter = []
    for ms in (5, 10, 20, 30):
        values = []
        for seed in (1, 2, 3):
            hits = groove(np.arange(65) * .5 + .5, jitter=ms / 1000, seed=seed)
            values.append(tempo.analyze(kit(hits, seed=seed), SR, 120)['even']['ms'])
        jitter.append({'jitter_ms': ms, 'measured': float(np.mean(values)), 'theory': .6745 * ms})
    out['jitter'] = jitter
    plain = np.arange(65) * .5 + .5
    ramp = [.5]
    for bpm in np.linspace(120, 126, 64):
        ramp.append(ramp[-1] + 60 / bpm)
    cases = {'on_time': (plain, 2), 'late_80ms': (plain + .08, 2), 'at_121': (np.arange(65) * 60 / 121 + .5, 2),
             'ramp_126': (ramp, 2), 'sixteenths': (plain, 4), 'at_100': (np.arange(65) * .6 + .5, 2)}
    out['table'] = {}
    for label, (beats, per_beat) in cases.items():
        r = tempo.analyze(kit(groove(beats, per_beat, jitter=.008, seed=4)), SR, 120)
        out['table'][label] = {'average': r['bpm_average'], 'keep': r['keep']['ratio'],
                               'even': r['even']['key'], 'even_ms': r['even']['ms']}
    return out


def performance_time(paths):
    parts = []
    while sum(len(p) for p in parts) < 240 * SR:
        for path in paths:
            parts.append(sf.read(path, dtype='float32', always_2d=True)[0].mean(axis=1))
            if sum(len(p) for p in parts) >= 240 * SR:
                break
    audio = np.concatenate(parts)[:240 * SR]
    began = time.perf_counter()
    tempo.analyze(audio, SR)
    return time.perf_counter() - began


# ---------------------------------------------------------------- report

def report(rows, synth, seconds):
    def share(values):
        return float(np.mean(values)) if values else 0.0

    def quantiles(values):
        return (float(np.median(values)), float(np.quantile(values, .95))) if values else (99.0, 99.0)

    gates = []

    def gate(name, ok, text):
        gates.append({'gate': name, 'pass': bool(ok), 'value': text})

    n = len(rows)
    t1 = share([abs(r['average'] / r['bpm'] - 1) <= .005 for r in rows])
    gate('T1', t1 >= .95, f'{t1:.1%} of {n} within 0.5%')
    multiple = share([r['multiple_ok'] for r in rows])
    fixed = share([abs(r['auto_fixed'] / r['bpm'] - 1) <= .005 for r in rows])
    gate('T2', multiple >= .8 and fixed >= .95, f'multiple {multiple:.1%}, corrected {fixed:.1%}')
    median, p95 = quantiles([e for r in rows for e in r['curve_errors']])
    gate('T3', median <= .01 and p95 <= .03, f'median {median:.2%}, p95 {p95:.2%}')
    bumps = [b for r in rows for b in r['bumps']]
    minutes = sum(r['seconds'] for r in rows) / 60
    false = sum(r['steady_spots'] for r in rows) / (minutes / 3)
    gate('T4', share(bumps) >= .8 and false <= 1, f'found {share(bumps):.1%} of {len(bumps)}, false {false:.2f} per 3 min')
    ordered = [j['measured'] for j in synth['jitter']]
    off = [j['measured'] / j['theory'] - 1 for j in synth['jitter']]
    gate('T5', all(np.diff(ordered) > 0) and max(map(abs, off)) <= .3,
         ' '.join(f"{j['jitter_ms']}ms:{j['measured']:.1f}/{j['theory']:.1f}" for j in synth['jitter']))
    leads = [item for r in rows for item in r['lead']]
    bad = [i for i in leads if i['change'] > .003 or abs(i['first_error']) > .05]
    kinds = ', '.join(f"{k} {sum(i['kind'] == k for i in bad)}" for k in ('silence', 'noise', 'count'))
    gate('T6', not bad, f'{len(leads) - len(bad)}/{len(leads)} ok (failed: {kinds})')
    table = synth['table']
    steady = [k for k in table if k != 'ramp_126']
    ok = all(table[k]['even'] == 'even' for k in steady) and table['at_121']['keep'] == 1 and \
        abs(table['at_100']['average'] - 100) <= 1
    gate('T7', ok, f"even {sum(table[k]['even'] == 'even' for k in steady)}/{len(steady)}, "
         f"121 keep {table['at_121']['keep']:.0%}, 100 -> {table['at_100']['average']}")
    groups = {key: [e for r in rows for e in r['live'][key]] for key in rows[0]['live']}
    groups['varying'] = [e for r in rows for e in r['live_varying']]
    stats = {key: quantiles(values) for key, values in groups.items()}
    gate('R1', all(m <= 1 and p <= 3 for m, p in stats.values()),
         ' '.join(f'{k} {m:.2f}/{p:.2f}' for k, (m, p) in stats.items()))
    wrong = share([w for r in rows for w in r['wrong_word']])
    told = [r['step_beats'] for r in rows]
    within = sum(b is not None and b <= 8 for b in told)
    gate('R2', wrong <= .05 and within == n,
         f'wrong word {wrong:.1%}, +5% told within 8 beats {within}/{n} '
         f'= {within / n:.1%} (median {np.median([b for b in told if b is not None] or [99]):.1f} beats)')
    cases = [c for r in rows for c in r['counts']]
    right = share([c['got'] == c['want'] and abs(c['start_error']) <= .05 for c in cases])
    gate('C1', right >= .9, f'count and start right in {right:.1%} of {len(cases)}')
    # Nine or more hat strokes in front are playing by the rule, so only real count-ins compare.
    led = [c for c in cases if c['count'] and c['want']]
    same = [c['change'] <= .003 and c['same_words'] for c in led]
    gate('C2', all(same), f'{sum(same)}/{len(same)} same verdicts and average within 0.3% '
         f"(worst change {max(c['change'] for c in led):.2%})")
    kept = [r['hat_opening'] for r in rows]
    gate('C3', all(kept), f'hat opening kept in {sum(kept)}/{len(kept)}')
    counted = [c for r in rows for c in r['live_counts']]
    early = sum(c['early_words'] for c in counted)
    median, p95 = quantiles([e for c in counted for e in c['errors']])
    wrong = share([w for c in counted for w in c['wrong']])
    gate('C5', not early and median <= 1 and p95 <= 3 and wrong <= .05,
         f'words during count {early}, after entry {median:.2f}/{p95:.2f}, wrong word {wrong:.1%}')
    gate('P1', seconds <= 15, f'4 min recording in {seconds:.1f} s')
    return gates


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('part', choices=['dev', 'holdout', 'dev2', 'confirm2'])
    parser.add_argument('--data', type=Path)
    parser.add_argument('--limit', type=int, help='every n-th recording only, up to this many (while iterating)')
    args = parser.parse_args()
    args.data = args.data or (FRESH if args.part.endswith('2') else DATA)
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
        os.environ[name] = '1'  # the four workers are the parallelism
    began = time.perf_counter()
    chosen = recordings(args.part, args.data)
    if args.limit:
        chosen = chosen[::max(1, len(chosen) // args.limit)][:args.limit]
    saved = OUTPUT / f'{args.part}-rows' / engine_stamp()
    saved.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUTPUT) as folder:
        jobs = [(i, path, midi, Path(folder),
                 saved / (hashlib.sha256(str(path.relative_to(args.data)).encode()).hexdigest()[:16] + '.json'))
                for i, (path, midi) in enumerate(chosen)]
        with ProcessPoolExecutor(max_workers=4) as pool:
            queued = sorted(jobs, key=lambda j: -j[1].stat().st_size)
            rows = []
            for row in pool.map(saved_evaluate, queued):
                rows.append(row)
                print(f'.. {len(rows)}/{len(jobs)}', file=sys.stderr, flush=True)
    synth = synthetic()
    seconds = performance_time([path for path, _ in chosen])
    gates = report(rows, synth, seconds)
    for g in gates:
        print(f"{g['gate']:3} {'PASS' if g['pass'] else 'FAIL'}  {g['value']}")
    for row in rows:
        for key in ('curve_errors', 'live', 'live_varying', 'wrong_word', 'live_counts'):
            row.pop(key)
    result = {'part': args.part, 'recordings': len(rows), 'gates': gates, 'synthetic': synth, 'rows': rows}
    (OUTPUT / f'{args.part}.json').write_text(json.dumps(result, indent=1, default=lambda v: v.item()), encoding='utf-8')
    print(f'{len(rows)} recordings, {time.perf_counter() - began:.0f} s -> {OUTPUT / (args.part + ".json")}')


if __name__ == '__main__':
    main()
