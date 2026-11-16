"""A prediction cache must never conceal mutation of its frozen source audio."""
import hashlib,json
import pytest
from evaluation import run


def test_cache_only_rejects_changed_audio_without_invoking_model(tmp_path,monkeypatch):
    dataset=tmp_path/'evaluation/datasets';dataset.mkdir(parents=True)
    audio=tmp_path/'audio.wav';audio.write_bytes(b'changed-audio')
    reference=tmp_path/'ref.json';reference.write_text('[]',encoding='utf-8')
    expected=hashlib.sha256(b'original-audio').hexdigest()
    track={'id':'frozen','audio':'audio.wav','reference':'ref.json','kit':'acoustic',
           'audio_sha256':expected,'reference_sha256':hashlib.sha256(reference.read_bytes()).hexdigest()}
    (dataset/'drums_only.json').write_text(json.dumps({'tracks':[track]}),encoding='utf-8')
    cache=tmp_path/'cache';cache.mkdir()
    (cache/'frozen.json').write_text(json.dumps({'model':'adt-str 1.0.0','variant':'setting-tau-0.8',
        'audio_sha256':expected,'preprocessing':run.PREPROCESSING,'inference':{},'events':[],
        'elapsed_seconds':0.,'duration':1.}),encoding='utf-8')
    monkeypatch.setattr(run.runtime,'ROOT',tmp_path)
    monkeypatch.setattr(run.runtime,'device',lambda:'cpu')
    monkeypatch.setattr(run,'cache_directory',lambda *_:cache)
    monkeypatch.setattr(run,'inference_signature',lambda:{})
    monkeypatch.setattr(run.subprocess,'run',lambda *a,**kw:None)
    monkeypatch.setattr(run,'transcribe',lambda *_:pytest.fail('Cache-only must not run a model'))
    with pytest.raises(RuntimeError,match='Frozen audio hash mismatch'):
        run.evaluate('drums_only',cache_only=True)
