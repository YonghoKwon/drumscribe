"""Select and freeze references BEFORE running the transcription model."""
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.instruments import EGMD_PITCH, G7, group
import pretty_midi
from remote_zip import RemoteZipFile

base = runtime.ROOT / 'evaluation/datasets/egmd'
manifest_path = runtime.ROOT / 'evaluation/datasets/drums_only.json'
if manifest_path.exists():
    raise SystemExit('Frozen manifest already exists. Refusing to reselect tracks.')
rows = list(csv.DictReader((base / 'downloads/e-gmd-v1.0.0.csv').open(encoding='utf-8')))
protocol = (runtime.ROOT / 'evaluation/PROTOCOL.md').read_text(encoding='utf-8')
classified = {}
for line in protocol.splitlines():
    cells = [cell.strip() for cell in line.split('|')]
    if len(cells) == 5 and cells[2] in ('어쿠스틱', '전자'):
        classified[cells[1]] = cells[2]
if set(classified) != {r['kit_name'] for r in rows} or len(classified) != 43:
    raise RuntimeError('Every metadata kit must have a frozen name classification')
kits = sorted((k for k, kind in classified.items() if kind == '어쿠스틱'),
              key=lambda k: hashlib.sha256(('ROUND-01:' + k).encode()).hexdigest())[:5]
eligible = [r for r in rows if r['split'] == 'test' and r['time_signature'] == '4-4' and r['kit_name'] in kits]
# Seed is a fixed string, not tuned. Initial 4 unique performances per kit.
eligible.sort(key=lambda r: hashlib.sha256(('ROUND-01:' + r['audio_filename']).encode()).hexdigest())
chosen, seen, kit_counts = [], set(), Counter()
for row in eligible:
    if kit_counts[row['kit_name']] < 4 and row['id'] not in seen:
        chosen.append(row)
        seen.add(row['id'])
        kit_counts[row['kit_name']] += 1
initial_audio = {r['audio_filename'] for r in chosen}
remaining = [r for r in eligible if r['audio_filename'] not in initial_audio]
remote = RemoteZipFile('https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip')
tracks, detail_counts = [], Counter()
with ZipFile(remote) as archive:
    def fetch(row, coverage_only=False):
        stem = str(Path(row['audio_filename']).with_suffix('')).replace('\\', '__').replace('/', '__')
        paths = {}
        for key, folder in (('midi_filename','midi'),):
            path = base / folder / row[key]
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_bytes(archive.read('e-gmd-v1.0.0/' + row[key]))
            paths[key] = path
        midi = pretty_midi.PrettyMIDI(str(paths['midi_filename']))
        refs = [{'onset': float(n.start), 'instrument': EGMD_PITCH[n.pitch], 'egmd_pitch': n.pitch, 'velocity': n.velocity}
                for inst in midi.instruments if inst.is_drum for n in inst.notes]
        added_counts = Counter(group(x['instrument'], detail=True) for x in refs)
        if coverage_only and not any(detail_counts[label] < 30 and added_counts[label] > 0 for label in G7):
            return
        path = base / 'audio' / row['audio_filename']
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(archive.read('e-gmd-v1.0.0/' + row['audio_filename']))
        paths['audio_filename'] = path
        reference = base / 'references_fix_a' / (stem + '.json')
        reference.parent.mkdir(parents=True, exist_ok=True)
        reference.write_text(json.dumps(refs, indent=2) + '\n', encoding='utf-8')
        for event in refs:
            if label := group(event['instrument'], detail=True):
                detail_counts[label] += 1
        record = {'id': stem, 'performance': row['id'], 'kit': row['kit_name'], 'split': row['split'],
                  'bpm': int(row['bpm']), 'duration_metadata': float(row['duration']),
                  'audio': paths['audio_filename'].relative_to(runtime.ROOT).as_posix(),
                  'midi': paths['midi_filename'].relative_to(runtime.ROOT).as_posix(),
                  'reference': reference.relative_to(runtime.ROOT).as_posix(),
                  'reference_sha256': hashlib.sha256(reference.read_bytes()).hexdigest(),
                  'audio_sha256': hashlib.sha256(paths['audio_filename'].read_bytes()).hexdigest(),
                  'midi_sha256': hashlib.sha256(paths['midi_filename'].read_bytes()).hexdigest()}
        tracks.append(record)
        print(record['id'], 'kit', record['kit'], 'references', len(refs), 'G7', dict(detail_counts), flush=True)
    for row in chosen:
        fetch(row)
    for row in remaining:
        if all(detail_counts[name] >= 30 for name in G7):
            break
        # Extend ONLY using reference sample counts, never model scores.
        fetch(row, coverage_only=True)
manifest = {'dataset': 'E-GMD v1.0.0', 'source': 'https://magenta.tensorflow.org/datasets/e-gmd',
            'license': 'CC BY 4.0', 'cache_set': 'drums_only_fix_a', 'reference_mapping': 'EGMD_PITCH',
            'protocol_sha256': hashlib.sha256((runtime.ROOT / 'evaluation/PROTOCOL.md').read_bytes()).hexdigest(),
            'selection': 'Official test split, 4/4. First 5 acoustic kits by SHA256(ROUND-01:kit_name), using precommitted name classifications. SHA256(ROUND-01:audio_filename) order; initial 4 unique performances/kit. Extend in same order ONLY when MIDI adds hits to a G7 class still below 30; include kit variants if needed. Stop when every G7 class has >=30 reference hits, or candidates exhausted. No model predictions used.',
            'kits': kits, 'g7_reference_counts': {x: detail_counts[x] for x in G7},
            'tracks': tracks, 'range_download_bytes': remote.downloaded}
manifest_path.write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
print('Frozen', len(tracks), 'tracks', flush=True)
