import hashlib
from pathlib import Path
from backend.app.pipeline import checkpoints


def make_checkpoint(root):
    target=root/'var/models/finetune/selected';target.mkdir(parents=True)
    for name,payload in [('model.safetensors',b'weights-A'),('config.json',b'{}'),('adt_config.yaml',b'{}')]:
        (target/name).write_bytes(payload)
    return target


def test_missing_finetune_falls_back_including_original_postprocessing(tmp_path,monkeypatch):
    monkeypatch.setattr(checkpoints.runtime,'ROOT',tmp_path)
    monkeypatch.setattr(checkpoints.runtime,'VAR',tmp_path/'var')
    monkeypatch.delenv('DRUMSCRIBE_TRANSCRIBER',raising=False)
    config=dict(transcription_checkpoint='finetuned',hat_postprocess='sustain050',finetune_postprocessing=dict(hat_postprocess='identity'))
    effective,choice=checkpoints.effective_config(config)
    assert choice['mode']=='original' and choice['signature']=={}
    assert effective['hat_postprocess']=='sustain050'


def test_original_override_and_weight_change_cache_isolation(tmp_path,monkeypatch):
    monkeypatch.setattr(checkpoints.runtime,'ROOT',tmp_path)
    monkeypatch.setattr(checkpoints.runtime,'VAR',tmp_path/'var')
    monkeypatch.delenv('DRUMSCRIBE_TRANSCRIBER',raising=False)
    target=make_checkpoint(tmp_path)
    config=dict(transcription_checkpoint='finetuned',hat_postprocess='sustain050',finetune_postprocessing=dict(hat_postprocess='identity'))
    effective,first=checkpoints.effective_config(config)
    assert effective['hat_postprocess']=='identity'
    assert first['signature']['finetune_weights_sha256']==hashlib.sha256(b'weights-A').hexdigest()
    (target/'model.safetensors').write_bytes(b'weights-B-longer')
    second=checkpoints.resolve(config)
    assert first['signature']!=second['signature']
    monkeypatch.setenv('DRUMSCRIBE_TRANSCRIBER','original')
    effective,original=checkpoints.effective_config(config)
    assert original['mode']=='original' and original['signature']=={}
    assert effective['hat_postprocess']=='sustain050'
