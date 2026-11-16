"""Roland annotations -> ADT reduced pitches, never upstream's GM conversion."""
import sys
import math
from functools import lru_cache
from backend.app.notation.instruments import EGMD_PITCH, ADT_PITCH
from training.common import SOURCE, ROOT, read

# Canonical reduced pitches. Ride bell is unsupported as a distinct ADT output:
# merge into ride for targets, retaining source bell identity in audit counters.
REDUCED = {
    'kick': 36, 'side_stick': 37, 'snare': 38, 'floor_tom': 41,
    'closed_hat': 42, 'pedal_hat': 43, 'open_hat': 44, 'mid_tom': 45,
    'crash': 46, 'high_tom': 47, 'ride': 48, 'ride_bell': 48,
}


def midi_events(path, *, strict=True):
    import pretty_midi
    midi = pretty_midi.PrettyMIDI(str(path))
    events = []
    for inst in midi.instruments:
        if inst.is_drum:
            for n in inst.notes:
                if strict:
                    label = EGMD_PITCH[n.pitch]  # fail closed on any unknown note
                else:
                    label = EGMD_PITCH.get(n.pitch, 'undocumented')
                events.append(dict(onset=float(n.start), offset=float(n.end),
                                   pitch=REDUCED.get(label), instrument=label,
                                   velocity=n.velocity, egmd_pitch=n.pitch))
    return sorted(events, key=lambda e: (e['onset'], e['pitch'] or -1, e['velocity']))


@lru_cache(maxsize=1)
def tokenizer():
    sys.path.insert(0, str(SOURCE))
    from modules.midi_tokenizer import MidiTokenizer, MidiTokenizerConfig
    return MidiTokenizer(MidiTokenizerConfig(False, 2, 3, 1, 0, True))


def tokens_for(events, start, duration=2.56):
    import torch
    notes = [[e['onset']-start, e['offset']-start, e['pitch'], e['velocity']]
             for e in events if start <= e['onset'] < start+duration]
    tok = tokenizer()
    # Already reduced: map_notes_to_Gm_custom would corrupt Roland articulations.
    return tok.notes_to_adt_tokens(torch.tensor(notes)) .long() if notes else tok.empty_adt_tokens().long()


def chunk_index(manifest, split):
    records = []
    for track in manifest['tracks']:
        if track['partition'] != split:
            continue
        events = midi_events(ROOT / track['midi'],strict='allowed_chunks' not in track)
        unknown=[e['onset'] for e in events if e['instrument']=='undocumented']
        indices=track.get('allowed_chunks',range(math.ceil(track['duration']/2.56)))
        for i in indices:
            start = i*2.56
            if any(start-2.56<=onset<start+2.56 for onset in unknown):
                raise RuntimeError('Admitted chunk contains undocumented-note contamination')
            subset = [e for e in events if start <= e['onset'] < start+2.56]
            weak = sum(e['velocity'] < 32 for e in subset)
            labels = {e['instrument'] for e in subset}
            weight = 1 + min(4, weak/4) + ('ride' in labels or 'ride_bell' in labels) + ('open_hat' in labels) + bool(labels & {'high_tom','mid_tom','floor_tom'})
            records.append(dict(track=track, start=start, tokens=tokens_for(subset,start), weight=weight))
    return records


@lru_cache(maxsize=8)
def load_wave(path):
    import torch
    import soundfile as sf
    import torchaudio
    from backend.app.pipeline.transcribe import normalize_peak
    audio, rate = sf.read(path, dtype='float32', always_2d=True)
    wave = torch.from_numpy(audio.mean(axis=1).copy())
    if rate != 24000:
        wave = torchaudio.functional.resample(wave, rate, 24000)
    return normalize_peak(wave)[0]


def batch(record, stem=False):
    import torch
    track = record['track']
    path = track.get('stem') if stem else track['audio']
    if not path:
        path = track['audio']
    wave = load_wave(str(ROOT/path))
    start = round(record['start']*24000)
    result = torch.zeros(61440)
    part = wave[start:start+61440]
    result[:len(part)] = part
    return result.unsqueeze(0), record['tokens'].unsqueeze(0)
