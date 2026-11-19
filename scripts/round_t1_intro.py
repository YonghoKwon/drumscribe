"""Rebuild the CPU quiet-intro experiment from public E-GMD one-shots."""

import argparse
import json
import os
from pathlib import Path

os.environ['CUDA_VISIBLE_DEVICES'] = ''
import numpy as np
import soundfile as sf
from backend.app import runtime

OUT = runtime.VAR / 'qa/round-t1/dev/sparse'
PUBLIC = Path('C:/Project/drumscribe')
RATE = 22050


def generate():
    from scipy.signal import resample_poly
    from math import gcd

    bank = {}
    manifest = json.loads((PUBLIC / 'evaluation/datasets/drums_only.json').read_bytes())
    for item in manifest['tracks']:
        rows = sorted(
            json.loads((PUBLIC / item['reference']).read_bytes()),
            key=lambda e: e['onset'],
        )
        for i, e in enumerate(rows[1:-1], 1):
            name, t = e['instrument'], e['onset']
            if (
                name not in ('side_stick', 'closed_hat', 'kick', 'snare')
                or name in bank
            ):
                continue
            if (
                min(t - rows[i - 1]['onset'], rows[i + 1]['onset'] - t) < 0.095
                or e['velocity'] < 45
            ):
                continue
            with sf.SoundFile(PUBLIC / item['audio']) as audio:
                sr = audio.samplerate
                audio.seek(round((t - 0.008) * sr))
                hit = audio.read(round(0.10 * sr), always_2d=True).mean(axis=1)
            # MIDI positions include pad-dependent latency. Reject late strikes
            # and align the audible rise before scheduling a ground-truth onset.
            peak = np.max(np.abs(hit))
            attack = np.flatnonzero(np.abs(hit) >= 0.15 * peak)
            if (
                not len(attack)
                or np.argmax(np.abs(hit)) > 0.025 * sr
                or attack[0] > 0.015 * sr
            ):
                continue
            hit = hit[attack[0] :]
            hit[-round(0.01 * sr) :] *= np.linspace(1, 0, round(0.01 * sr))
            d = gcd(RATE, sr)
            bank[name] = resample_poly(hit / max(abs(hit)), RATE // d, sr // d)
        if len(bank) == 4:
            break
    assert len(bank) == 4, bank.keys()
    drum = np.zeros(64 * RATE)
    events = []
    for tick in range(512):
        bar, pos = divmod(tick, 16)
        if bar < 8 and (bar % 2 or pos > 4):
            continue
        hits = []
        if pos % 2 == 0:
            hits.append('closed_hat')
        if pos in (0, 8):
            hits.append('kick')
        if pos in (4, 12):
            hits.append('side_stick' if bar < 8 else 'snare')
        for name in hits:
            t = tick / 8 + 0.05
            start = round(t * RATE)
            hit = bank[name]
            drum[start : start + len(hit)] += (
                hit * (0.0631 if bar < 8 else 1) * (0.65 if name == 'closed_hat' else 1)
            )
            events.append(dict(grid_tick=tick, onset=t, instrument=name))
    t = np.arange(len(drum)) / RATE
    backing = 0.12 * np.sin(2 * np.pi * 110 * t) + 0.07 * np.sin(2 * np.pi * 165 * t)
    for name, data in [('dry', drum), ('band', drum + backing)]:
        sf.write(OUT / (name + '.wav'), data * 0.45, RATE, subtype='FLOAT')
    (OUT / 'truth.json').write_text(json.dumps(events))


def run(mode, label):
    import torch
    from backend.app.pipeline import candidates, beats, transcribe
    from backend.app.pipeline.separate import separate

    # Windows CUDA enumeration can ignore an empty visibility mask.
    runtime.device = lambda: 'cpu'
    assert not torch.cuda.is_initialized()
    torch.set_num_threads(4)
    path = OUT / (mode + '.wav')
    if mode == 'band':
        stem = OUT / 'separated/drums.wav'
        path = stem if stem.exists() else separate(path, stem.parent)
    stages = {}

    def trace(fn):
        original = getattr(candidates, fn)

        def wrapper(*args, **kwargs):
            result = original(*args, **kwargs)
            if fn == 'overlap_events':
                stages['primary'] = args[-1]
            stages[fn] = result
            return result

        setattr(candidates, fn, wrapper)

    for fn in ['overlap_events', 'weak_events']:
        trace(fn)
    result = transcribe.transcribe(path)
    stages['raw'] = result['events']
    (OUT / f'{mode}-{label}-raw.json').write_text(json.dumps(result))
    stages['beat'] = beats.track(path, result['events'])
    stages['normalization'] = result['normalization']
    (OUT / f'{mode}-{label}.json').write_text(json.dumps(stages))


def diagnose(mode):
    """Replay the frozen raw detections through beat tracking and score writing."""
    from backend.app.notation.score import write_score
    from backend.app.notation.instruments import INSTRUMENTS
    from scripts.round_t1_real import UNIT, evaluate

    truth = json.loads((OUT / 'truth.json').read_bytes())
    stages = json.loads((OUT / f'{mode}-main.json').read_bytes())

    def metrics(events):
        def rows(items, intro):
            return [
                (round(x['onset'] * UNIT), x['instrument'])
                for x in items
                if (x['onset'] < 16) == intro
            ]

        return {
            name: evaluate(rows(truth, intro), rows(events, intro), align=False)[
                'micro'
            ]
            for name, intro in [('intro', True), ('body', False)]
        }

    report = {
        name: metrics(stages[name])
        for name in ('primary', 'overlap_events', 'weak_events', 'raw')
    }
    for label in ('main', 't1'):
        current = json.loads((OUT / f'{mode}-{label}.json').read_bytes())
        raw = current['raw']
        beat = current['beat']
        start, end = beat.get('performance_start', 0), beat.get('performance_end', 64)
        chosen = [e for e in raw if start <= e['onset'] < end]
        grid = write_score(
            chosen,
            end,
            beat['bpm'],
            beat['first_beat'],
            OUT / f'{mode}-{label}.musicxml',
        )
        # Use the same origin convention as the score player. Collisions at
        # one staff position are one printed note.
        printed = {}
        for e in grid['events']:
            if e['instrument'] in INSTRUMENTS:
                tick = e['grid_tick'] + e.get('subtick', 0) / 2
                onset = (
                    beat['first_beat']
                    + (tick + grid['lead_in_origin_tick']) * 15 / beat['bpm']
                )
                printed[tick, e['instrument']] = dict(e, onset=onset)
        report[label] = dict(
            raw=metrics(raw),
            window=[start, end],
            bpm=beat['bpm'],
            first_beat=beat['first_beat'],
            selected=metrics(chosen),
            printed=metrics(printed.values()),
        )
    (OUT / f'{mode}-metrics.json').write_text(json.dumps(report, indent=2))
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['generate', 'dry', 'band', 'diagnose'])
    p.add_argument('label', nargs='?', default='t1')
    args = p.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.mode == 'generate':
        generate()
    elif args.mode == 'diagnose':
        for mode in ('dry', 'band'):
            diagnose(mode)
    else:
        run(args.mode, args.label)
