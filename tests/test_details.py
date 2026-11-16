"""Acoustic articulation must preserve attacks and reject cymbal contamination."""
import numpy as np
import soundfile as sf
from backend.app.pipeline.details import hat_features, reclassify_hats, clean_toms


def test_acoustic_sustain_separates_decay_without_adding_or_moving_attacks(tmp_path):
    sr=16000
    t=np.arange(sr)/sr
    noise=np.random.default_rng(7).normal(size=sr)
    # Two equally loud noisy attacks: fast closed decay, then sustained open.
    signal=np.zeros(sr)
    for onset,decay in ((.1,.012),(.5,.3)):
        active=(t>=onset)&(t<onset+.2)
        signal[active]=noise[active]*np.exp(-(t[active]-onset)/decay)
    path=tmp_path/'hats.wav';sf.write(path,signal,sr,subtype='FLOAT')
    events=[dict(onset=.1,instrument='closed_hat',velocity=2,model_pitch=42),
            dict(onset=.5,instrument='closed_hat',velocity=90,model_pitch=42)]
    changed=reclassify_hats(events,'sustain050',features=hat_features(path,events))
    assert [e['instrument'] for e in changed] == ['closed_hat','open_hat']
    assert [{k:v for k,v in e.items() if k!='instrument'} for e in changed] == [
        {k:v for k,v in e.items() if k!='instrument'} for e in events]
    assert events[1]['instrument']=='closed_hat'


def test_previous_crash_and_next_hat_block_sustain_inference(tmp_path):
    sr=16000
    wave=np.random.default_rng(3).normal(size=sr).astype('float32')
    path=tmp_path/'bleed.wav';sf.write(path,wave,sr,subtype='FLOAT')
    events=[dict(onset=.1,instrument='crash'),dict(onset=.3,instrument='closed_hat'),
            dict(onset=.38,instrument='closed_hat')]
    features=hat_features(path,events)
    assert not features[1]['clean']
    assert reclassify_hats(events,'sustain050',features=features)==events


def test_sparse_contaminated_toms_retain_originals(tmp_path):
    path=tmp_path/'short.wav';sf.write(path,np.zeros(4000),16000)
    events=[dict(onset=.1,instrument='high_tom'),dict(onset=.1,instrument='kick'),
            dict(onset=.2,instrument='floor_tom')]
    assert clean_toms(path,events,'clean_peak')==events


def test_detail_policy_never_reuses_old_prediction_cache(tmp_path,monkeypatch):
    import json
    import pytest
    from backend.app.pipeline import transcribe
    from evaluation.cache import cache_directory
    docs=tmp_path/'docs';docs.mkdir()
    config=dict(transcription_strategy='weak',secondary_hat_policy='onsets_only',tom_postprocess='spectral_adaptive')
    path=docs/'runtime-config.json';path.write_text(json.dumps(config),encoding='utf-8')
    monkeypatch.setattr(transcribe.runtime,'ROOT',tmp_path)
    before=cache_directory(dict(cache_set='frozen'),'drums_only')
    assert 'hat_postprocess' not in transcribe.inference_signature()
    path.write_text(json.dumps({**config,'hat_postprocess':'sustain050'}),encoding='utf-8')
    assert cache_directory(dict(cache_set='frozen'),'drums_only')!=before
    path.write_text(json.dumps({**config,'hat_postprocess':'typo'}),encoding='utf-8')
    with pytest.raises(ValueError,match='Unknown hat_postprocess'):
        transcribe.inference_signature()
