import json
import xml.etree.ElementTree as ET
import pytest
from backend.app import runtime
from backend.app.notation.instruments import INSTRUMENTS
from backend.app.notation.score import quantize, write_score, measure_errors
from evaluation.cache import cache_directory
from required_assets import require_asset


def test_all_instruments_chords_and_original_times(tmp_path):
    events = [{'onset': .133, 'instrument': name, 'velocity': 100} for name in INSTRUMENTS]
    output = tmp_path / 'kit.musicxml'
    result = write_score(events, 3.1, 120, .5, output)
    assert [x['onset'] for x in result['events']] == [.133]*len(events)
    assert min(x['grid_tick'] for x in result['events']) >= 0
    assert not measure_errors(output)
    root = ET.parse(output).getroot()
    notes = root.findall('.//note[unpitched]')
    assert len(notes) == len(events)
    assert {x.findtext('notehead','normal') for x in notes} >= {'x','circle-x','diamond','normal'}
    assert {(x.findtext('unpitched/display-step'),int(x.findtext('unpitched/display-octave'))) for x in notes} == {(x.step,x.octave) for x in INSTRUMENTS.values()}
    assert len(root.findall('.//midi-instrument')) == len(INSTRUMENTS)


def test_fixed_grid_half_up_and_empty_audio_measure(tmp_path):
    events, measures, origin = quantize([{'onset': .0625, 'instrument': 'kick'}], 2, 120, 0)
    assert events[0]['grid_tick'] == 1
    result = write_score([], .25, 120, 0, tmp_path/'empty.musicxml')
    assert result['measure_count'] == 1
    assert not measure_errors(tmp_path/'empty.musicxml')


@pytest.mark.parametrize('bpm,first', [(0,0),(float('nan'),0),(401,0),(120,-.1),(120,4)])
def test_invalid_manual_grid_rejected(bpm, first):
    with pytest.raises(ValueError):
        quantize([],3,bpm,first)


def test_all_evaluation_songs_have_complete_measures():
    checked = 0
    for set_name in ('drums_only','band_mix'):
        manifest_path = runtime.ROOT / f'evaluation/datasets/{set_name}.json'
        assert manifest_path.exists(), f'Required frozen evaluation set missing: {set_name}'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for track in manifest['tracks']:
            path = cache_directory(manifest, set_name) / (track['id']+'.musicxml')
            require_asset(path)
            assert path.exists(), f'Missing score: {track["id"]}'
            assert not measure_errors(path), track['id']
            checked += 1
    assert checked >= 28
