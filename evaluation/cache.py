"""Keep predictions and notation isolated by the complete preprocessing config."""
import hashlib
import json
from backend.app import runtime
from backend.app.pipeline.transcribe import PREPROCESSING, inference_signature


def cache_directory(manifest, set_name):
    key = {'model': 'adt-str 1.0.0', 'variant': 'setting-tau-0.8',
           'preprocessing': PREPROCESSING, 'inference':inference_signature()}
    fingerprint = hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]
    return runtime.VAR / 'evaluation' / manifest.get('cache_set', set_name) / fingerprint
