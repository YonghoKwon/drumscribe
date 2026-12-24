import json

import pytest

from backend.app import runtime


def require_asset(path):
    if not path.exists():
        pytest.skip(f'Required local asset missing: {path}')


def require_transcriber():
    from backend.app.pipeline.checkpoints import effective_config

    config = json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    checkpoint = runtime.ROOT / effective_config(config)[1]['path']
    for name in ('model.safetensors', 'config.json', 'adt_config.yaml'):
        require_asset(checkpoint / name)
    require_asset(runtime.VAR / 'models/adt-str-source/adt_transcriber.py')
