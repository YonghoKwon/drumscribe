from backend.app.pipeline.beats import drum_grid, performance_window
import pytest


def test_pickup_backbeat_and_logo_are_separated_without_editing_raw_attacks():
    events = [{'onset':.2,'instrument':'kick'}]
    bpm, first = 90., 6.65
    for bar in range(16):
        for tick in range(8):
            onset = first + (bar*4+tick/2)*60/bpm
            events.append({'onset':onset,'instrument':'closed_hat'})
            if tick in (0,4): events.append({'onset':onset,'instrument':'kick'})
            if tick in (2,6): events.append({'onset':onset,'instrument':'snare'})
        events.append({'onset':first+bar*240/bpm,'instrument':'crash'})
    original = [dict(e) for e in events]
    result = drum_grid(events, 52., 90.1, allow_octaves=False)
    assert abs(result['bpm']-bpm) < .05
    assert abs(result['first_beat']-first) < .02
    assert result['performance_start'] == first
    assert events == original


def test_empty_and_very_short_passage_require_manual_review():
    assert performance_window([], 2.) == (0., 2.)
    assert drum_grid([], 2., 120.)['manual_first_beat']


@pytest.mark.parametrize('seed',[30.,300.])
def test_refinement_seed_outside_search_range_requests_manual_grid(seed):
    events=[{'onset':i*.25,'instrument':'kick' if i%2==0 else 'snare'} for i in range(16)]
    result=drum_grid(events,4.,seed,allow_octaves=False)
    assert result['bpm']==seed
    assert result['manual_first_beat']
    assert result['warning']


def test_a_drum_break_inside_the_song_is_kept_and_edge_stings_are_dropped():
    def groove(start, bars, bpm=120.):
        return [{'onset': start + i*30/bpm, 'instrument': 'closed_hat'} for i in range(bars*8)]
    first, second = groove(5., 8), groove(5.+16.+6., 12)
    logo = [{'onset': .2, 'instrument': 'kick'}, {'onset': .4, 'instrument': 'crash'}]
    ending = [{'onset': second[-1]['onset']+5., 'instrument': 'crash'}]
    start, end = performance_window(logo+first+second+ending, 70.)
    # Both halves around the six-second break are inside one span.
    assert start == first[0]['onset'] and end == second[-1]['onset']
    # A single passage behaves as before.
    assert performance_window(logo+first, 30.) == (first[0]['onset'], first[-1]['onset'])
    # With nothing long enough to be a passage, the longest burst is still returned.
    assert performance_window(logo, 5.) == (.2, .4)


def test_separated_quiet_phrases_follow_the_body_grid_without_shifting_it():
    body = [dict(onset=16.05+i*.25,instrument='closed_hat') for i in range(128)]
    opening = [dict(onset=.05+bar*2+offset,instrument='closed_hat')
               for bar in (0,2,4,6) for offset in (0,.25,.5)]
    # Neither a chord nor an isolated count-in supplies evidence for several bars.
    aligned = drum_grid(opening+body,50,120,allow_octaves=False)
    assert aligned['performance_start']==pytest.approx(.05)
    assert aligned['bpm']==pytest.approx(drum_grid(body,50,120,allow_octaves=False)['bpm'])
    count = [dict(onset=12.05+i*.25,instrument='closed_hat') for i in range(4)]
    assert drum_grid(count+body,50,120,allow_octaves=False)['performance_start']==body[0]['onset']
