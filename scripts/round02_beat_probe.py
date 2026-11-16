"""Retry the originally unavailable primary beat model, serially."""
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
started = time.perf_counter()
try:
    from beat_this.inference import Audio2Beats
    tracker = Audio2Beats(checkpoint_path='final0', device=runtime.device(), dbn=False)
    result = {'available': True, 'checkpoint': 'final0', 'dbn': False}
except Exception as exc:
    result = {'available': False, 'checkpoint': 'final0', 'error': f'{type(exc).__name__}: {exc}'}
    chain = []
    nested = exc.__context__
    while nested is not None and len(chain) < 4:
        chain.append(f'{type(nested).__name__}: {nested}')
        nested = nested.__context__
    result['cause_chain'] = chain
result['seconds'] = time.perf_counter() - started
(runtime.ROOT/'docs/verification/round-02-beat-retry.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result), flush=True)
