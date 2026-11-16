import xml.etree.ElementTree as ET

import pytest

from backend.app.notation.marks import derive_marks
from backend.app.notation.score import write_score, measure_errors

# 120 BPM: one 16th = 0.125 s.
ORDER = ['grace', 'chord', 'unpitched', 'duration', 'instrument', 'voice', 'type', 'dot',
         'stem', 'notehead', 'beam', 'notations']


def score(tmp_path, events, duration=2.):
    path = tmp_path / 'marks.musicxml'
    result = write_score(events, duration, 120., 0., path)
    return ET.parse(path).getroot(), result, path


def assert_valid_order(root):
    for note in root.iter('note'):
        tags = [child.tag for child in note if child.tag != 'rest']
        assert tags == sorted(tags, key=ORDER.index), tags


def groove():
    events = []
    for tick in range(0, 32, 2):
        events.append({'onset': tick * .125, 'instrument': 'closed_hat'})
    for tick in (0, 8, 16, 24):
        events.append({'onset': tick * .125, 'instrument': 'kick'})
    for tick in (4, 12, 20, 28):
        events.append({'onset': tick * .125, 'instrument': 'snare'})
    events.append({'onset': 3 * .125, 'instrument': 'open_hat'})
    return events


def test_ghost_note_keeps_head_shape_and_adds_parentheses(tmp_path):
    root, result, path = score(tmp_path, [
        {'onset': 0., 'instrument': 'snare', 'ghost': True},
        {'onset': .25, 'instrument': 'closed_hat', 'ghost': True},
        {'onset': .5, 'instrument': 'snare'}])
    heads = [(h.text, h.get('parentheses')) for h in root.iter('notehead')]
    assert heads == [('normal', 'yes'), ('x', 'yes'), ('normal', None)]
    assert result['events'][0]['ghost'] is True
    assert_valid_order(root)
    assert not measure_errors(path)


def test_accent_merges_with_open_hat_notations(tmp_path):
    root, result, path = score(tmp_path, [
        {'onset': 0., 'instrument': 'open_hat', 'accent': True},
        {'onset': .125, 'instrument': 'snare', 'accent': True},
        {'onset': .25, 'instrument': 'kick', 'accent': True},
        {'onset': .5, 'instrument': 'snare'}])
    notes = root.findall('.//note[unpitched]')
    assert [len(n.findall('notations')) for n in notes] == [1, 1, 0, 1]
    assert len(root.findall('.//notations/articulations/accent')) == 3
    hat = notes[0].find('notations')
    assert [c.tag for c in hat] == ['technical', 'articulations']
    assert hat.find('technical/open-string') is not None
    assert result['events'][1]['accent'] is True
    assert_valid_order(root)  # beams stay before <notations>
    assert not measure_errors(path)


def test_flam_is_slashed_grace_before_main_note_without_duration(tmp_path):
    root, result, path = score(tmp_path, [
        {'onset': 0., 'instrument': 'snare', 'flam': True},
        {'onset': 0., 'instrument': 'closed_hat'},
        {'onset': .5, 'instrument': 'kick', 'flam': True},
        {'onset': 1., 'instrument': 'snare'}])
    notes = root.findall('.//measure/note')
    graces = [n for n in notes if n.find('grace') is not None]
    assert len(graces) == 2
    for grace in graces:
        assert grace.find('grace').get('slash') == 'yes'
        assert grace.find('duration') is None
        assert grace.find('beam') is None
        assert grace.findtext('type') == 'eighth'
        assert list(grace)[0].tag == 'grace'
        main = notes[notes.index(grace) + 1]
        assert main.find('grace') is None and main.find('rest') is None
        assert main.findtext('voice') == grace.findtext('voice')
    assert graces[0].find('instrument').get('id') == 'I_snare'
    assert graces[0].findtext('voice') == '1'
    assert graces[1].find('instrument').get('id') == 'I_kick'
    assert graces[1].findtext('voice') == '2'
    assert graces[1].findtext('stem') == 'down'
    assert result['events'][0]['flam'] is True
    assert_valid_order(root)
    assert not measure_errors(path)


def test_thirty_second_notes_raise_divisions_and_use_three_beams(tmp_path):
    # Beat 1: four 32nds then two 16ths. Beat 3: dotted 16th + 32nd.
    events = [{'onset': 0., 'instrument': 'snare'},
              {'onset': 0., 'instrument': 'snare', 'subtick': 1},
              {'onset': .125, 'instrument': 'snare'},
              {'onset': .125, 'instrument': 'snare', 'subtick': 1},
              {'onset': .25, 'instrument': 'snare'},
              {'onset': .375, 'instrument': 'snare'},
              {'onset': 1., 'instrument': 'high_tom'},
              {'onset': 1.125, 'instrument': 'high_tom', 'subtick': 1},
              {'onset': 0., 'instrument': 'kick'},
              {'onset': 2.5, 'instrument': 'kick'}]
    root, result, path = score(tmp_path, events, duration=4.)
    assert root.findtext('.//divisions') == '8'
    assert [b.findtext('duration') for b in root.iter('backup')] == ['32', '32']
    attacks = root.findall('.//measure[@number="1"]/note[unpitched]')
    hands = [n for n in attacks if n.findtext('voice') == '1']
    assert [(n.findtext('type'), n.findtext('duration'), n.find('dot') is not None) for n in hands] == [
        ('32nd', '1', False)] * 4 + [('16th', '2', False)] * 2 + [('16th', '3', True), ('32nd', '1', False)]
    beams = [{b.get('number'): b.text for b in n.findall('beam')} for n in hands]
    assert beams[:6] == [
        {'1': 'begin', '2': 'begin', '3': 'begin'},
        {'1': 'continue', '2': 'continue', '3': 'continue'},
        {'1': 'continue', '2': 'continue', '3': 'continue'},
        {'1': 'continue', '2': 'continue', '3': 'end'},
        {'1': 'continue', '2': 'continue'},
        {'1': 'end', '2': 'end'}]
    assert beams[6:] == [{'1': 'begin', '2': 'begin'},
                         {'1': 'end', '2': 'end', '3': 'backward hook'}]
    assert len(root.findall('.//measure')) == 2
    assert result['merged_events'] == 0
    assert [e.get('subtick', 0) for e in result['events'][:4]] == [0, 1, 0, 1]
    assert_valid_order(root)
    assert not measure_errors(path)


def test_awkward_subtick_gaps_fill_with_rests_and_keep_measure_length(tmp_path):
    # Every (16th, subtick) pair alone and in combination with a later attack.
    for first in range(8):
        for second in range(first + 1, 9):
            events = [{'onset': (first // 2) * .125, 'instrument': 'snare', 'subtick': first % 2},
                      {'onset': (second // 2) * .125, 'instrument': 'snare', 'subtick': second % 2},
                      {'onset': .125, 'instrument': 'kick', 'subtick': 1, 'flam': True}]
            root, _, path = score(tmp_path, events)
            assert not measure_errors(path)
            assert len(root.findall('.//note[unpitched]')) - len(root.findall('.//note[grace]')) == 3
            assert_valid_order(root)


def test_invalid_subtick_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        write_score([{'onset': 0., 'instrument': 'snare', 'subtick': 2}], 2., 120., 0., tmp_path / 'x.musicxml')


def test_events_without_new_fields_are_written_exactly_as_before(tmp_path):
    plain = groove()
    explicit = [{**e, 'ghost': False, 'accent': False, 'flam': False, 'subtick': 0} for e in plain]
    a, b = tmp_path / 'a.musicxml', tmp_path / 'b.musicxml'
    write_score(plain, 4., 120., 0., a)
    write_score(explicit, 4., 120., 0., b)
    text = a.read_text(encoding='utf-8')
    assert text == b.read_text(encoding='utf-8')
    assert '<grace' not in text and 'parentheses' not in text and 'accent' not in text
    assert '32nd' not in text and 'number="3"' not in text
    root = ET.parse(a).getroot()
    assert [d.text for d in root.iter('divisions')] == ['4']
    assert [x.findtext('duration') for x in root.iter('backup')] == ['16', '16']
    # Legacy 16th-grid rhythm of the first beat: 8th hat, dotted-8th-free 16th pair with open hat.
    hands = [n for n in root.findall('.//measure[@number="1"]/note[unpitched]') if n.findtext('voice') == '1' and n.find('chord') is None]
    assert [(n.findtext('type'), n.findtext('duration')) for n in hands[:3]] == [('eighth', '2'), ('16th', '1'), ('16th', '1')]
    assert not measure_errors(a)


def test_all_marks_together_keep_every_measure_complete(tmp_path):
    events = groove()
    events[0]['accent'] = True
    for e in events:
        if e['instrument'] == 'snare':
            e['flam'] = e['onset'] < 1
            e['ghost'] = e['onset'] > 2
        if e['instrument'] == 'open_hat':
            e['accent'] = True
    events.append({'onset': 3.5, 'instrument': 'snare', 'subtick': 1, 'ghost': True, 'accent': True})
    root, _, path = score(tmp_path, events, duration=4.)
    assert root.findall('.//grace') and root.findall('.//accent') and root.findall('.//note[type="32nd"]')
    assert root.findall('.//notehead[@parentheses="yes"]')
    assert_valid_order(root)
    assert not measure_errors(path)


def test_derive_marks_thresholds_and_no_op():
    events = [{'onset': 0., 'instrument': 'snare', 'velocity': 20},
              {'onset': 1., 'instrument': 'snare', 'velocity': 120},
              {'onset': 2., 'instrument': 'closed_hat', 'velocity': 20},
              {'onset': 3., 'instrument': 'kick', 'velocity': 120},
              {'onset': 4., 'instrument': 'snare'}]
    untouched = derive_marks(events)
    assert untouched == events and all(a is not b for a, b in zip(untouched, events))
    marked = derive_marks(events, ghost_below=40, accent_above=100)
    assert [e.get('ghost', False) for e in marked] == [True, False, False, False, False]
    assert [e.get('accent', False) for e in marked] == [False, True, False, True, False]
    assert all('ghost' not in e and 'accent' not in e for e in events)  # inputs not mutated
    assert derive_marks(events, ghost_below=40)[1].get('accent') is None
    assert derive_marks(events, accent_above=100)[0].get('ghost') is None
    # Boundaries are strict and explicit marks win.
    assert 'ghost' not in derive_marks([{'instrument': 'snare', 'velocity': 40}], ghost_below=40)[0]
    assert 'accent' not in derive_marks([{'instrument': 'kick', 'velocity': 100}], accent_above=100)[0]
    assert derive_marks([{'instrument': 'snare', 'velocity': 5, 'ghost': False}], ghost_below=40)[0]['ghost'] is False
