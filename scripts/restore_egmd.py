"""Restore ONLY the committed evaluation list; never reselect on a fresh checkout."""
import hashlib
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
from remote_zip import RemoteZipFile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('--include-v1', action='store_true', help='Also restore archived MIDI/audio for mapping regression tests')
parser.add_argument('--include-g8', action='store_true', help='Also restore frozen reference-count-only G8 supplement')
args = parser.parse_args()
names = ['drums_only'] + (['drums_only_v1'] if args.include_v1 else []) + (['drums_only_g8'] if args.include_g8 else [])
tracks = [track for name in names for track in json.loads(
    (root / f'evaluation/datasets/{name}.json').read_text(encoding='utf-8'))['tracks']]
remote = RemoteZipFile('https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip')
with ZipFile(remote) as archive:
    for track in tracks:
        for key in ('audio','midi'):
            target = root / track[key]
            relative = target.relative_to(root / f'evaluation/datasets/egmd/{key}')
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read('e-gmd-v1.0.0/' + relative.as_posix()))
            if hashlib.sha256(target.read_bytes()).hexdigest() != track[key+'_sha256']:
                raise RuntimeError('Frozen dataset hash mismatch: ' + track['id'])
        print('verified', track['id'], flush=True)
