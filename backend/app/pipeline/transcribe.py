from backend.app import runtime
from backend.app.notation.instruments import ADT_PITCH
from functools import lru_cache
import sys
import time


@lru_cache(maxsize=1)
def model():
    import torch
    torch.manual_seed(0)
    sys.path.insert(0, str(runtime.VAR / 'models/adt-str-source'))
    from adt_transcriber import ADTTranscriber
    return ADTTranscriber.from_pretrained(str(runtime.VAR / 'models/adt-str'), variant='setting-tau-0.8', device=runtime.device())


def transcribe(path):
    import soundfile as sf
    import torch
    started = time.perf_counter()
    samples, sr = sf.read(path, dtype='float32', always_2d=True)
    transcriber = model()
    waveform = transcriber._prepare_waveform(torch.from_numpy(samples.mean(axis=1)), sr)
    # The pinned helper exposes raw decoded times here, before MIDI serialization.
    notes = transcriber._transcribe_waveform(waveform).cpu().tolist()
    duration = len(samples) / sr
    events = []
    for onset, offset, pitch, velocity in notes:
        pitch = int(pitch)
        if 0 <= onset < duration:
            events.append({'onset': float(onset), 'offset': float(offset),
                           'instrument': ADT_PITCH.get(pitch, 'unsupported'),
                           'model_pitch': pitch, 'velocity': int(velocity)})
    return {'model': 'adt-str 1.0.0', 'variant': 'setting-tau-0.8',
            'device': runtime.device(), 'duration': duration,
            'elapsed_seconds': time.perf_counter()-started,
            'events': sorted(events, key=lambda e: (e['onset'], e['model_pitch']))}
