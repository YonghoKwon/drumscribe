from collections import Counter
import hashlib
import json
from backend.app import runtime
from backend.app.notation.instruments import G7, group
from evaluation.integrity import reference_hash_matches
from required_assets import require_asset


def test_frozen_reference_manifest_and_assets_agree():
    manifest = json.loads((runtime.ROOT / 'evaluation/datasets/drums_only.json').read_text(encoding='utf-8'))
    assert len({x['id'] for x in manifest['tracks']}) == len(manifest['tracks'])
    assert len(manifest['tracks']) >= 10
    assert len({x['kit'] for x in manifest['tracks']}) >= 3
    kit_counts = Counter(x['kit'] for x in manifest['tracks'])
    assert len(kit_counts) == 5 and min(kit_counts.values()) >= 4
    reference_counts = Counter()
    for track in manifest['tracks']:
        for key in ('audio', 'midi'):
            path = (runtime.ROOT / track[key]).resolve()
            assert path.is_relative_to(runtime.ROOT)
            require_asset(path)
            assert hashlib.sha256(path.read_bytes()).hexdigest() == track[key+'_sha256']
        refs = json.loads((runtime.ROOT / track['reference']).read_text(encoding='utf-8'))
        assert reference_hash_matches(runtime.ROOT / track['reference'],track['reference_sha256'])
        reference_counts.update(group(x['instrument'], True) for x in refs)
    assert {x: reference_counts[x] for x in G7} == manifest['g7_reference_counts']
    assert all(reference_counts[x] >= 30 for x in G7)


def test_frozen_band_fallback_has_eight_distinct_performances_and_fixed_gains():
    manifest = json.loads((runtime.ROOT / 'evaluation/datasets/band_mix.json').read_text(encoding='utf-8'))
    assert len(manifest['tracks']) >= 8
    assert len({x['performance'] for x in manifest['tracks']}) == len(manifest['tracks'])
    assert manifest['drum_gain'] == 1.0
    assert manifest['backing_gain'] == .5
    assert manifest['leading_samples_removed'] == 31
    source = json.loads((runtime.ROOT / 'evaluation/datasets/drums_only.json').read_text(encoding='utf-8'))
    sources = {t['id']: t for t in source['tracks']}
    for track in manifest['tracks']:
        path = runtime.ROOT / track['audio']
        require_asset(path)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == track['audio_sha256']
        assert track['reference'] == sources[track['source_egmd_track']]['reference']
        assert track['midi'] == sources[track['source_egmd_track']]['midi']
