"""Fail closed before any training device/model initialization."""
from training.common import ROOT, DATA, read, digest


def validate_inputs(prepared, manifest=None):
    manifest = manifest or read(ROOT/'training/manifest.json')
    source = {t['audio']: t for t in manifest['tracks']}
    excluded = set(manifest['excluded_performances'])
    for path, sha in manifest['frozen_manifests'].items():
        if digest(ROOT/path.replace('\\', '/')) != sha:
            raise RuntimeError('Frozen evaluation manifest changed')
    seen = set()
    for track in prepared['tracks']:
        key = track.get('original_audio', track['audio'])
        if key in seen or key not in source:
            raise RuntimeError('Unapproved or duplicate training member')
        seen.add(key)
        original = source[key]
        for field in ('performance','partition','official_split','midi','allowed_chunks','drummer','session'):
            if track.get(field) != original.get(field):
                raise RuntimeError('Training metadata mismatch: '+field)
        if track['performance'] in excluded or track['official_split'] != 'train':
            raise RuntimeError('Evaluation performance in training')
        if (track['drummer']=='drummer3') != (track['partition']=='validation'):
            raise RuntimeError('Training validation drummer mismatch')
        for field in ('audio','midi','stem'):
            if field in track and not (ROOT/track[field]).resolve().is_relative_to(DATA.resolve()):
                raise RuntimeError('Training path outside approved dataset')
        if track.get('stem') and digest(ROOT/track['stem']) != track['stem_sha256']:
            raise RuntimeError('Prepared stem changed')
    if seen != set(source):
        raise RuntimeError('Prepared training membership mismatch')
    return {'recordings':len(seen), 'evaluation_overlap':len({t['performance'] for t in prepared['tracks']}&excluded),
            'user_material_paths':sum(not (ROOT/t['audio']).resolve().is_relative_to(DATA.resolve()) for t in prepared['tracks'])}
