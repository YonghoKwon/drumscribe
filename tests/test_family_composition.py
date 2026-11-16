from backend.app.pipeline.ensemble import compose


def test_family_ownership_preserves_simultaneous_chords_and_uses_one_source():
    def hit(instrument,pitch,velocity=80):
        return dict(instrument=instrument,model_pitch=pitch,onset=1.,velocity=velocity)
    original=[hit('closed_hat',42),hit('kick',36),hit('crash',49),hit('closed_hat',42,90)]
    tuned=[hit('open_hat',46),hit('snare',38),hit('crash',49,100)]
    result=compose(dict(o=original,f=tuned),dict(rest='f',hat='o',crash='f'))
    assert {e['instrument'] for e in result}=={'closed_hat','snare','crash'}
    assert len(result)==3
    assert next(e['velocity'] for e in result if e['instrument']=='closed_hat')==90


def test_missing_selection_returns_original_fallback(monkeypatch,tmp_path):
    from backend.app.pipeline import ensemble
    monkeypatch.setattr(ensemble.runtime,'ROOT',tmp_path)
    assert ensemble.selected({}) is None


def test_changed_composition_cannot_reuse_prediction_signature(monkeypatch,tmp_path):
    import json
    from backend.app.pipeline import ensemble
    monkeypatch.setattr(ensemble.runtime,'ROOT',tmp_path)
    folder=tmp_path/'training';folder.mkdir()
    path=folder/'round05-selection.json'
    composition=dict(rest='original-w1h1',hat='original-w1h1',crash='original-w1h1')
    payload=dict(composition=composition,weights_sha256='unused-original-only')
    path.write_text(json.dumps(payload),encoding='utf-8')
    first=ensemble.signature({})
    payload['composition']['hat']='original-w0h0'
    path.write_text(json.dumps(payload),encoding='utf-8')
    second=ensemble.signature({})
    assert first['composition']!=second['composition']
    assert first['selection_sha256']!=second['selection_sha256']
