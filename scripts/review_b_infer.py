"""Serial, resumable measurement via upstream public APIs on frozen tracks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime
from backend.app.notation.instruments import ADT_PITCH
from review_progress import update
import numpy as np
import pretty_midi
import soundfile as sf
import torch

OUT = runtime.VAR/'review-b'
OUT.mkdir(exist_ok=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen():
    path = ROOT/'docs/verification/review-b-protocol.json'
    subprocess.run(['git', 'ls-files', '--error-unmatch', str(path)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', str(path)], check=True)
    protocol = json.loads(path.read_text())
    supplement = ROOT/'docs/verification/review-b-normalization-protocol.json'
    subprocess.run(['git', 'ls-files', '--error-unmatch', str(supplement)], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', str(supplement)], check=True)
    protocol['candidates'].append(json.loads(supplement.read_text())['candidate'])
    for name, expected in protocol['sets'].items():
        assert digest(ROOT/f'evaluation/datasets/{name}.json') == expected
    for item in protocol['files']:
        assert digest(ROOT/item['file']) == item['sha256']
    return protocol


def inputs(name):
    manifest = json.loads((ROOT/f'evaluation/datasets/{name}.json').read_text())
    for track in manifest['tracks']:
        source = ROOT/track['audio']
        assert digest(source) == track['audio_sha256']
        if name == 'band_mix':
            source = runtime.VAR/'evaluation'/manifest['cache_set']/track['id']/'drums.wav'
            assert source.exists(), 'Frozen separation must exist; never substitute reference stem'
        yield track, source


def main(candidate):
    protocol = frozen()
    config = next((c for c in protocol['candidates'] if c['id'] == candidate), None)
    torch.manual_seed(0)
    if candidate == 'adtof':
        sys.path.insert(0, str(runtime.VAR/'models/adtof-pytorch/src'))
        from adtof_pytorch import transcribe_to_midi, PeakPicker, LABELS_5
    else:
        assert config
        sys.path.insert(0, str(runtime.VAR/'models/adt-str-source'))
        from adt_transcriber import ADTTranscriber
        model_path = runtime.VAR/'models'/('adt-str' if config['variant'].endswith('0.8') else 'review-b-adt')
        transcriber = ADTTranscriber.from_pretrained(str(model_path), variant=config['variant'], device=runtime.device())
        original_sample = transcriber.model.sample
        original_transcribe = transcriber._transcribe_waveform
        stats, captured = [], []

        def sample(*args, **kwargs):
            tokens = original_sample(*args, **kwargs)
            for row in tokens:
                values = row.cpu().numpy()
                eos = np.flatnonzero(values == transcriber.tokenizer.EOS_token)
                notes = transcriber.tokenizer.decode(values)
                stats.append({'length': int(eos[0]+1) if len(eos) else len(values),
                              'hit_limit_without_eos': not len(eos) and len(values) >= kwargs['max_length'],
                              'notes': len(notes), 'last_onset': float(notes[:,0].max()) if len(notes) else None,
                              'unique_decoded_notes': len(np.unique(notes.numpy(),axis=0)) if len(notes) else 0,
                              'last_24_tokens': values[-24:].tolist()})
            return tokens

        def capture(*args, **kwargs):
            notes = original_transcribe(*args, **kwargs)
            captured.append(notes.cpu().tolist())
            return notes

        transcriber.model.sample = sample
        transcriber._transcribe_waveform = capture
    for name in protocol['sets']:
        for index, (track, source) in enumerate(inputs(name)):
            directory = OUT/candidate/name
            directory.mkdir(parents=True, exist_ok=True)
            target = directory/(track['id']+'.json')
            if target.exists():
                record = json.loads(target.read_text())
                assert record['candidate'] == candidate and record['config'] == config
                assert record['audio_sha256'] == track['audio_sha256'] and record['input_sha256'] == digest(source)
                continue
            print(candidate, name, index+1, track['id'], flush=True)
            started = time.perf_counter()
            if candidate == 'adtof':
                activations = transcribe_to_midi(source, directory/(track['id']+'.mid'), device=runtime.device(), return_activations=True)
                peaks = PeakPicker(thresholds=protocol['adtof']['thresholds'], fps=100).pick(activations, labels=LABELS_5)[0]
                mapping = {35:'kick', 38:'snare', 47:'mid_tom', 42:'closed_hat', 49:'crash'}
                events = [{'onset': onset, 'instrument': mapping[pitch], 'velocity': 100, 'model_pitch': pitch}
                          for pitch,times in peaks.items() for onset in times]
                diagnostics = {'thresholds': protocol['adtof']['thresholds'], 'native_classes': 5}
            else:
                stats.clear()
                captured.clear()
                # Execute the documented public PATH API, including its own audio loader.
                normalized_peak = None
                if candidate == 'peak08':
                    prepared = transcriber._load_audio(source)
                    normalized_peak = float(prepared.abs().max())
                    prepared = prepared / (normalized_peak or 1.0)
                    midi = transcriber.transcribe(prepared.squeeze(0), sample_rate=transcriber.sample_rate, output_dir=directory,
                                                   max_length=config['max_length'], batch_size=config['batch_size'])
                else:
                    midi = transcriber.transcribe(source, output_dir=directory,
                                                   max_length=config['max_length'], batch_size=config['batch_size'])
                audio, sr = sf.read(source, dtype='float32', always_2d=True)
                duration = len(audio)/sr
                events = [{'onset': float(onset), 'instrument': ADT_PITCH.get(int(pitch), 'unsupported'),
                           'velocity': int(velocity), 'model_pitch': int(pitch)}
                          for onset, offset, pitch, velocity in captured[0] if 0 <= onset < duration]
                # Compare prepared waveform with production's mono-before-resample path.
                official = transcriber._load_audio(source)
                production = transcriber._prepare_waveform(torch.from_numpy(audio.mean(axis=1)), sr)
                diagnostics = {'chunks': list(stats), 'sample_rate_in': sr, 'channels': audio.shape[1],
                               'sample_rate_model': transcriber.sample_rate, 'chunk_seconds': transcriber.input_sec,
                               'normalization': 'full-clip upstream eval peak normalization' if candidate == 'peak08' else 'none',
                               'normalization_gain': 1/(normalized_peak or 1.0) if candidate == 'peak08' else 1.0,
                               'input_peak': float(np.abs(audio).max(initial=0)),
                               'input_rms': float(np.sqrt(np.mean(audio**2))),
                               'prepared_max_abs_difference': float((official-production).abs().max()),
                               'public_midi_note_count': sum(len(inst.notes) for inst in pretty_midi.PrettyMIDI(str(midi)).instruments),
                               'raw_note_count_before_duration_filter': len(captured[0])}
            record = {'candidate': candidate, 'set': name, 'id': track['id'], 'audio_sha256': track['audio_sha256'],
                      'input_sha256': digest(source), 'config': config, 'device': runtime.device(),
                      'elapsed_seconds': time.perf_counter()-started, 'events': sorted(events, key=lambda e:(e['onset'],e['model_pitch'])),
                      'diagnostics': diagnostics}
            target.write_text(json.dumps(record, indent=2)+'\n', encoding='utf-8')
            stage = 3 if candidate == 'public08' else 4
            done = sum(len(list((OUT/c/name).glob('*.json'))) for c in ([candidate] if stage == 3 else ['length1024','batch1','tau04','tau06','adtof','peak08']) for name in protocol['sets'])
            update(stage, f'{candidate}: {name} {index+1}; GPU serial; frozen tracks/settings.',
                   'G3/G4/G7 FAIL 유지. ADTOF는 조사에만 사용하며 비상업 CC BY-NC-SA 4.0; 주력 구성 변경 없음.' if candidate == 'adtof' else '',
                   percent=round(100*done/(28 if stage == 3 else 168)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('candidate', choices=['public08','length1024','batch1','tau04','tau06','adtof','peak08'])
    main(parser.parse_args().candidate)
