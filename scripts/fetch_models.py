"""Fetch only the approved tau-0.8 checkpoint; no user token required."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'Pierfrancesco/adt-str'
destination = ROOT / 'var/models/adt-str'
destination.mkdir(parents=True, exist_ok=True)
with urlopen(f'https://huggingface.co/api/models/{MODEL}', timeout=60) as response:
    info = json.load(response)
revision = info['sha']
records = []
for item in info['siblings']:
    name = item['rfilename']
    if not name.startswith('setting-tau-0.8/'):
        continue
    target = destination / name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with urlopen(f'https://huggingface.co/{MODEL}/resolve/{revision}/{name}', timeout=120) as source, target.open('wb') as output:
            while chunk := source.read(1024 * 1024):
                output.write(chunk)
    record = {'file': name, 'bytes': target.stat().st_size, 'sha256': hashlib.sha256(target.read_bytes()).hexdigest()}
    records.append(record)
    print(json.dumps(record), flush=True)
manifest = {'repository': MODEL, 'revision': revision, 'variant': 'setting-tau-0.8', 'source_revision': '77dbef225e7029478ebfb916f20c7a00274f0f12', 'files': records}
(ROOT / 'docs/model-lock.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
