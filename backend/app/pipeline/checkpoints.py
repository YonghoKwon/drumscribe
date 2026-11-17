"""Explicit local fine-tune opt-in, identity-aware caches, portable original fallback."""
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
from backend.app import runtime


@lru_cache(maxsize=4)
def _digest(path, size, mtime_ns):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        while block:=f.read(1024*1024):h.update(block)
    return h.hexdigest()


def file_digest(path):
    path=Path(path);s=path.stat()
    # Small selection/config files can be rewritten with the same length and
    # filesystem timestamp. Hash their actual bytes; retain the stat cache for
    # large immutable checkpoints where rereading gigabytes would be costly.
    if s.st_size<=1024*1024:return hashlib.sha256(path.read_bytes()).hexdigest()
    return _digest(str(path),s.st_size,s.st_mtime_ns)


def resolve(config=None, *, mode=None):
    if config is None:
        config=json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    mode=mode or os.environ.get('DRUMSCRIBE_TRANSCRIBER',config.get('transcription_checkpoint','original'))
    if mode not in ('original','finetuned'):raise ValueError('Unknown transcription_checkpoint')
    original=runtime.VAR/'models/adt-str/setting-tau-0.8'
    if mode=='original':return dict(path=str(original),mode='original',signature={})
    path=runtime.ROOT/config.get('finetune_checkpoint','var/models/finetune/selected')
    required=[path/n for n in ('model.safetensors','config.json','adt_config.yaml')]
    if not all(p.is_file() for p in required):
        return dict(path=str(original),mode='original',signature={},fallback='fine-tuned weights/config missing')
    sha=file_digest(required[0])
    expected=config.get('finetune_sha256')
    if expected and sha!=expected:raise RuntimeError('Fine-tuned checkpoint hash mismatch')
    signature=dict(finetune_weights_sha256=sha,finetune_config_sha256=file_digest(required[1]),
                   finetune_adt_config_sha256=file_digest(required[2]))
    return dict(path=str(path),mode='finetuned',signature=signature)


def effective_config(config):
    from backend.app.pipeline.ensemble import requested
    if requested(config):
        # Compositions are handled before this single-model path. Missing local
        # selection/weights always restores the original postprocessing too.
        return config,resolve(config,mode='original')
    selected=resolve(config)
    if selected['mode']=='finetuned':
        config={**config,**config.get('finetune_postprocessing',{})}
    return config,selected
