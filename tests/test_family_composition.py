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
