"""Restore ONLY the committed evaluation list; never reselect on a fresh checkout."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from remote_zip import RemoteZipFile

root = Path(__file__).resolve().parents[1]
manifest = json.loads((root / 'evaluation/datasets/drums_only.json').read_text(encoding='utf-8'))
remote = RemoteZipFile('https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip')
with ZipFile(remote) as archive:
    for track in manifest['tracks']:
        for key in ('audio','midi'):
            target = root / track[key]
            relative = target.relative_to(root / f'evaluation/datasets/egmd/{key}')
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read('e-gmd-v1.0.0/' + relative.as_posix()))
            if hashlib.sha256(target.read_bytes()).hexdigest() != track[key+'_sha256']:
                raise RuntimeError('Frozen dataset hash mismatch: ' + track['id'])
        print('verified', track['id'], flush=True)
