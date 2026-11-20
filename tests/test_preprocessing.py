import json
import pytest
import torch
from backend.app.pipeline.transcribe import normalize_peak, PREPROCESSING
from evaluation.cache import cache_directory


@pytest.mark.parametrize('peak', [0., 1e-12, PREPROCESSING['minimum_peak'] / 2])
def test_silence_and_near_zero_are_not_amplified(peak):
    wave = torch.tensor([[-peak, 0., peak]])
    result, info = normalize_peak(wave)
    assert torch.equal(result, wave)
    assert torch.isfinite(result).all()
    assert info['gain'] == 1.


def test_full_clip_peak_preserves_relative_dynamics():
    wave = torch.tensor([[-.25, .125, 0., .0625]])
    result, info = normalize_peak(wave)
    torch.testing.assert_close(result, torch.tensor([[-1., .5, 0., .25]]))
    assert info == {'input_peak': .25, 'gain': 4.}
    assert normalize_peak(torch.empty(0))[0].numel() == 0


@pytest.mark.parametrize('value', [float('nan'), float('inf')])
def test_nonfinite_audio_fails_explicitly(value):
    with pytest.raises(ValueError, match='non-finite'):
        normalize_peak(torch.tensor([value]))


def test_cache_key_changes_with_preprocessing_and_never_uses_legacy(monkeypatch):
    manifest = {'cache_set': 'drums_only_fix_a'}
    before = cache_directory(manifest, 'drums_only')
    assert before.parent.name == manifest['cache_set']
    monkeypatch.setitem(PREPROCESSING, 'minimum_peak', 1e-4)
    assert before != cache_directory(manifest, 'drums_only')
    monkeypatch.setitem(PREPROCESSING, 'normalization', 'none')
    assert before != cache_directory(manifest, 'drums_only')


def test_transcription_applies_normalization_to_model_input(tmp_path, monkeypatch):
    import numpy as np
    import soundfile as sf
    from backend.app.pipeline import transcribe as module
    seen = []

    class Model:
        cfg = {'inference': {'batch_size': 8}}

        def _prepare_waveform(self, wave, sr):
            return wave.unsqueeze(0)

        def _transcribe_waveform(self, wave):
            seen.append(wave)
            return torch.empty((0, 4))

    monkeypatch.setattr(module, 'model', Model)
    from backend.app.pipeline import adt_decode
    monkeypatch.setattr(adt_decode, 'decode_sources', lambda helper, waves, size:
                        {key: helper._transcribe_waveform(w) for key, w in waves.items()})
    source = tmp_path / 'stem.wav'
    sf.write(source, np.array([[-.25, -.25], [.125, .125]]), 24000, subtype='FLOAT')
    result = module.transcribe(source,strategy='peak08')
    torch.testing.assert_close(seen[0], torch.tensor([[-1., .5]]))
    assert result['preprocessing'] == PREPROCESSING
    assert result['normalization']['gain'] == 4.
    assert json.loads(json.dumps(result))['events'] == []


def test_quiet_prefix_recovers_only_confirmed_new_attacks(monkeypatch):
    from types import SimpleNamespace
    from backend.app.pipeline import candidates

    rate = 1000
    wave = torch.zeros(1, 12 * rate)
    wave[:, 5000::500] = 1.
    assert candidates.quiet_prefix(wave, rate) == 0
    wave[:, 200:5000:500] = .06
    assert candidates.quiet_prefix(wave, rate) == 5
    original = [{'onset':.2,'instrument':'kick'}]
    def decode(model, prefix, duration):
        assert prefix.shape == (1, 5000) and duration == 5
        assert prefix.abs().max().item() == pytest.approx(.96)
        return [dict(onset=t,instrument=name) for t,name in
                [(.2,'kick'),(.7,'snare'),(1.,'snare'),(1.2,'crash')]]
    monkeypatch.setattr(candidates,'decoded',decode)
    recovered = candidates.recover_quiet_intro(SimpleNamespace(sample_rate=rate),wave,original)
    assert recovered == original + [dict(onset=.7,instrument='snare')]
    assert len(original)==1
