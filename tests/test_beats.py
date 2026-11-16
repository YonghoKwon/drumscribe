from backend.app.pipeline.beats import drum_grid, performance_window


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
