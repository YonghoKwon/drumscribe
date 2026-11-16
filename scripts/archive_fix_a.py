"""Preserve v1 bytes, caches and same-audio remapped controls; no inference."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.instruments import EGMD_PITCH, G7, group
import pretty_midi


root = runtime.ROOT
for name in ('drums_only', 'band_mix'):
    if (root / f'evaluation/datasets/{name}_v1.json').exists():
        raise SystemExit('v1 archive already exists; refusing to overwrite')
for name in ('drums_only', 'band_mix'):
    source = root / f'evaluation/datasets/{name}.json'
    archived = source.with_name(name + '_v1.json')
    shutil.copyfile(source, archived)
    for result in (root / 'evaluation/results').glob(name + '*'):
        shutil.copyfile(result, result.with_name(result.name.replace(name, name + '_v1', 1)))
    shutil.copytree(runtime.VAR / 'evaluation' / name, runtime.VAR / 'evaluation' / (name + '_v1'))
    manifest = json.loads(archived.read_text(encoding='utf-8'))
    histogram = Counter()
    for track in manifest['tracks']:
        midi = pretty_midi.PrettyMIDI(str(root / track['midi']))
        reference = [{'onset': float(n.start), 'instrument': EGMD_PITCH[n.pitch],
                      'egmd_pitch': n.pitch, 'velocity': n.velocity}
                     for inst in midi.instruments if inst.is_drum for n in inst.notes]
        target = root / 'evaluation/datasets/egmd/references_v1_remapped' / (Path(track['reference']).name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(reference, indent=2) + '\n', encoding='utf-8')
        track['reference'] = target.relative_to(root).as_posix()
        track['reference_sha256'] = hashlib.sha256(target.read_bytes()).hexdigest()
        histogram.update(group(x['instrument'], True) for x in reference)
    manifest['cache_set'] = name + '_v1'
    manifest['reference_mapping'] = 'EGMD_PITCH'
    if name == 'drums_only':
        manifest['g7_reference_counts'] = {x: histogram[x] for x in G7}
    (root / f'evaluation/datasets/{name}_v1_remapped.json').write_text(
        json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    source.unlink()  # Original bytes preserved above; allow the new frozen selection.
    print('Archived', name, len(manifest['tracks']), 'tracks; remapped control ready', flush=True)
