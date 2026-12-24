"""Independent official Roland mapping checks plus every frozen raw MIDI note."""
import ast
import json
from pathlib import Path
from backend.app import runtime
from backend.app.notation.instruments import ADT_PITCH, EGMD_PITCH
import pretty_midi
from required_assets import require_asset


def test_official_roland_articulations():
    # GMD official Drum Mapping table, also used by E-GMD sequences.
    families = {
        'kick': [36], 'snare': [38, 40], 'side_stick': [37],
        'high_tom': [48, 50], 'mid_tom': [45, 47], 'floor_tom': [43, 58],
        'open_hat': [46, 26], 'closed_hat': [42, 22], 'pedal_hat': [44],
        'crash': [49, 55, 57, 52], 'ride': [51, 59], 'ride_bell': [53],
    }
    assert EGMD_PITCH == {pitch: label for label, pitches in families.items() for pitch in pitches}


def test_every_frozen_egmd_pitch_is_supported_and_matches_original_midi():
    for name in ('drums_only', 'drums_only_v1_remapped', 'band_mix'):
        manifest = json.loads((runtime.ROOT / f'evaluation/datasets/{name}.json').read_text(encoding='utf-8'))
        for track in manifest['tracks']:
            path = runtime.ROOT / track['midi']
            require_asset(path)
            midi = pretty_midi.PrettyMIDI(str(path))
            expected = [(float(n.start), n.pitch, n.velocity) for inst in midi.instruments if inst.is_drum for n in inst.notes]
            refs = json.loads((runtime.ROOT / track['reference']).read_text(encoding='utf-8'))
            assert [(x['onset'], x['egmd_pitch'], x['velocity']) for x in refs] == expected
            assert all(pitch in EGMD_PITCH for _, pitch, _ in expected)
            assert all(x['instrument'] == EGMD_PITCH[x['egmd_pitch']] != 'unsupported' for x in refs)


def test_all_26_adt_outputs_match_pinned_upstream():
    # Read AST without importing upstream inference code or loading a model.
    source = runtime.VAR / 'models/adt-str-source/utils/mapping_utils.py'
    require_asset(source)
    tree = ast.parse(source.read_text(encoding='utf-8'))
    names = next(ast.literal_eval(node.value) for node in ast.walk(tree)
                 if isinstance(node, ast.Assign) and any(isinstance(t, ast.Attribute) and
                 t.attr == 'GM_reduced_name_convention' for t in node.targets))
    expected_labels = [
        'kick', 'kick', 'side_stick', 'snare', 'hand_clap', 'snare', 'floor_tom',
        'closed_hat', 'pedal_hat', 'open_hat', 'mid_tom', 'crash', 'high_tom', 'ride',
        'china', 'tambourine', 'splash', 'cowbell', 'vibraslap', 'congas_timbales',
        'shaker', 'whistle', 'guiro', 'claves', 'cuica', 'triangle',
    ]
    expected_names = ['Acoustic Bass Drum', 'Bass Drum 1', 'Side Stick', 'Acoustic Snare',
        'Hand Clap', 'Electric Snare', 'Floor Tom', 'Closed Hi Hat', 'Pedal Hi-Hat',
        'Open Hi-Hat', 'Mid Tom', 'Crash Cymbal', 'High Tom', 'Ride Cymbal',
        'Chinese Cymbal', 'Tambourine', 'Splash Cymbal', 'Cowbell', 'Vibraslap',
        'Congas & Timbales', 'Shaker', 'Whistle', 'Guiro', 'Claves', 'Cuica', 'Triangle']
    assert names == dict(zip(range(35, 61), expected_names))
    assert ADT_PITCH == dict(zip(range(35, 61), expected_labels))
