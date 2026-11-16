"""Fetch only the approved tau-0.8 checkpoint; no user token required."""
import hashlib
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MODEL = 'Pierfrancesco/adt-str'
destination = ROOT / 'var/models/adt-str'
destination.mkdir(parents=True, exist_ok=True)
lock_path = ROOT / 'docs/model-lock.json'
expected = json.loads(lock_path.read_text(encoding='utf-8')) if lock_path.exists() else None
if expected:
    revision = expected['revision']
    info = {'siblings': [{'rfilename': x['file']} for x in expected['files']]}
else:
    with urlopen(f'https://huggingface.co/api/models/{MODEL}', timeout=60) as response:
        info = json.load(response)
    revision = info['sha']
source_revision = '77dbef225e7029478ebfb916f20c7a00274f0f12'
source_dir = ROOT / 'var/models/adt-str-source'
if not source_dir.exists():
    subprocess.run(['git', 'clone', '--no-checkout', 'https://github.com/pier-maker92/ADT_STR.git', str(source_dir)], check=True)
    subprocess.run(['git', '-C', str(source_dir), 'checkout', source_revision], check=True)
actual_revision = subprocess.check_output(['git', '-C', str(source_dir), 'rev-parse', 'HEAD'], text=True).strip()
if actual_revision != source_revision:
    raise RuntimeError('ADT_STR source checkout does not match the pinned source revision')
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
    if expected and record != next(x for x in expected['files'] if x['file'] == name):
        raise RuntimeError('Checkpoint hash mismatch: ' + name)
    records.append(record)
    print(json.dumps(record), flush=True)
manifest = {'repository': MODEL, 'revision': revision, 'variant': 'setting-tau-0.8', 'source_revision': source_revision, 'files': records}
if not expected:
    lock_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
