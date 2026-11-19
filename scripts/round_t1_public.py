"""Measure default cached detections for the two public sets without inference."""

from pathlib import Path
import json
from scripts.round_t1_real import evaluate, aggregate, UNIT
from backend.app.pipeline.transcribe import inference_signature

PUBLIC = Path('C:/Project/drumscribe')


def rows(events):
    return [(round(e['onset'] * UNIT), e['instrument']) for e in events]


def measure():
    import os

    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    import sys
    from types import SimpleNamespace
    import torch
    import soundfile as sf
    from backend.app import runtime
    from backend.app.pipeline.transcribe import normalize_peak
    from backend.app.pipeline.candidates import quiet_prefix
    from evaluation.integrity import reference_hash_matches

    sys.path.insert(0, str(runtime.VAR / 'models/adt-str-source'))
    from adt_transcriber import ADTTranscriber
    from utils.config_utils import load_config

    cfg = load_config(
        str(runtime.VAR / 'models/adt-str/setting-tau-0.8/adt_config.yaml')
    )
    helper = SimpleNamespace(
        sample_rate=int(cfg['shared']['sample_rate']), device='cpu'
    )
    torch.set_num_threads(2)
    baseline = inference_signature()
    assert baseline.pop('quiet_intro') == 'local_peak16_flux_v1'
    results = {}
    for name in ('drums_only', 'band_mix'):
        manifest = json.loads(
            (PUBLIC / f'evaluation/datasets/{name}.json').read_bytes()
        )
        tracks = []
        for item in manifest['tracks']:
            cache = (
                PUBLIC / 'var/evaluation' / manifest['cache_set'] / '48fb1bb35d15a8c1'
            )
            raw = json.loads((cache / (item['id'] + '.json')).read_bytes())
            assert raw['audio_sha256'] == item['audio_sha256']
            assert raw['inference'] == baseline
            assert reference_hash_matches(
                PUBLIC / item['reference'], item['reference_sha256']
            )
            source = (
                PUBLIC / item['audio']
                if name == 'drums_only'
                else cache / item['id'] / 'drums.wav'
            )
            samples, sr = sf.read(source, always_2d=True, dtype='float32')
            wave = ADTTranscriber._prepare_waveform(
                helper, torch.from_numpy(samples.mean(axis=1)), sr
            )
            wave, _ = normalize_peak(wave)
            if quiet_prefix(wave, helper.sample_rate):
                raise RuntimeError(
                    f"Changed inference path for {item['id']}. Cache alone cannot verify Q2."
                )
            reference = json.loads((PUBLIC / item['reference']).read_bytes())
            tracks.append(evaluate(rows(reference), rows(raw['events']), align=False))
        results[name] = aggregate(tracks)
        results[name]['tracks'] = len(tracks)
    return results


if __name__ == '__main__':
    print(json.dumps(measure(), indent=2))
