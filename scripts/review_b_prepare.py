"""Download public comparison variants into var; never alter the production lock."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime

lock = json.loads((ROOT/'docs/model-lock.json').read_text())
records = []
for variant in ('setting-tau-0.4', 'setting-tau-0.6'):
    for name in ('adt_config.yaml', 'config.json', 'model.safetensors'):
        relative = variant+'/'+name
        target = runtime.VAR/'models/review-b-adt'/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with urlopen(f'https://huggingface.co/{lock["repository"]}/resolve/{lock["revision"]}/{relative}', timeout=120) as source, target.open('wb') as output:
                while chunk := source.read(1024*1024):
                    output.write(chunk)
        records.append({'file': target.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'bytes': target.stat().st_size})
        print(relative, target.stat().st_size, flush=True)
adtof = runtime.VAR/'models/adtof-pytorch'
revision = subprocess.check_output(['git', '-C', str(adtof), 'rev-parse', 'HEAD'], text=True).strip()
assert revision == '85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9'
weight = adtof/'src/adtof_pytorch/data/adtof_frame_rnn_pytorch_weights.pth'
assert weight.exists()
records.append({'file': weight.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(weight.read_bytes()).hexdigest(), 'bytes': weight.stat().st_size})
protocol = {
    'purpose': 'Measurement only; production model/config, gates, tolerance and track selection unchanged',
    'adt_source_revision': lock['source_revision'], 'adt_hf_revision': lock['revision'],
    'adtof_source': 'https://github.com/xavriley/ADTOF-pytorch', 'adtof_revision': revision,
    'files': records,
    'sets': {name: hashlib.sha256((ROOT/f'evaluation/datasets/{name}.json').read_bytes()).hexdigest() for name in ('drums_only', 'band_mix')},
    'split': 'SHA256(performance UTF-8) integer parity: even=selection, odd=holdout. Shared drum/band performance stays together. No track exclusion.',
    'selection': 'Choose highest pooled selection 3-class micro-F1 among ADT candidate configs; ties by candidate order; evaluate chosen config unchanged on holdout. ADTOF and hybrid separately compared on both halves.',
    'candidates': [
        {'id': 'public08', 'variant': 'setting-tau-0.8', 'max_length': 512, 'batch_size': 8},
        {'id': 'length1024', 'variant': 'setting-tau-0.8', 'max_length': 1024, 'batch_size': 8},
        {'id': 'batch1', 'variant': 'setting-tau-0.8', 'max_length': 512, 'batch_size': 1},
        {'id': 'tau04', 'variant': 'setting-tau-0.4', 'max_length': 512, 'batch_size': 8},
        {'id': 'tau06', 'variant': 'setting-tau-0.6', 'max_length': 512, 'batch_size': 8},
    ],
    'adtof': {'thresholds': [0.22, 0.24, 0.32, 0.22, 0.30], 'fps': 100, 'labels': [35, 38, 47, 42, 49], 'policy': 'Upstream defaults, no threshold tuning or lowering'},
    'five_classes': {'kick': ['kick'], 'snare': ['snare', 'side_stick'], 'hat': ['closed_hat', 'open_hat', 'pedal_hat'], 'tom': ['high_tom', 'mid_tom', 'floor_tom'], 'cymbal': ['crash', 'ride', 'ride_bell', 'china', 'splash']},
    'hybrid': 'Calculation only: replace ADT kick/snare/hat onsets with ADTOF. For each ADTOF snare/hat onset, copy nearest baseline ADT subclass within 50ms if present; otherwise snare/closed_hat default. Keep ADT detailed tom/cymbal events. No production implementation; evaluate raw onset with unchanged matching.',
}
(ROOT/'docs/verification/review-b-protocol.json').write_text(json.dumps(protocol, indent=2)+'\n', encoding='utf-8')
