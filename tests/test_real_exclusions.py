from evaluation.real import assess, grids


def test_frozen_mask_is_symmetric_and_instrument_specific():
    reference = dict(song='gaehwa', bpm=120, first_downbeat_seconds=0,
        selected_measures=[1], bars=[dict(number=1, hits=[
            dict(tick=0,instrument='kick'), dict(tick=4,instrument='snare',uncertain=True)],
            excluded_grid_positions=[dict(tick=0,instrument='high_tom'),
                                     dict(tick=8,instrument='open_hat')])])
    events = [dict(onset=t,instrument=i,velocity=1) for t,i in
              [(0,'kick'),(0,'high_tom'),(.5,'snare'),(1,'open_hat'),(1,'crash')]]
    rr, pp = grids(reference, events, 2)
    assert rr == {(1,0,'kick')}
    assert pp == {(1,0,'kick'),(1,8,'crash')}
    result = assess(reference, dict(events=events,duration=2))
    assert result['grid_f1']['hat']['reference'] == 0
    assert result['all_micro']['f1'] == 2/3


def test_fractional_excluded_note_does_not_widen_the_grid_tolerance():
    reference = dict(song='gaehwa',bpm=120,first_downbeat_seconds=0,
        selected_measures=[1],bars=[dict(number=1,hits=[dict(tick=0,instrument='snare')],
            excluded_hits=[dict(tick=None,beat_fraction='1/8',instrument='snare')],
            excluded_grid_positions=[dict(tick=14,instrument='snare')])])
    rr,pp=grids(reference,[dict(onset=.125,instrument='snare',velocity=1),
                          dict(onset=1.75,instrument='snare',velocity=1)],2)
    assert rr == {(1,0,'snare')}
    assert pp == {(1,1,'snare')}


def test_excluded_grace_tom_does_not_erase_other_tom_in_family_score():
    reference=dict(song='gaehwa',bpm=120,first_downbeat_seconds=0,selected_measures=[1],
        bars=[dict(number=1,hits=[dict(tick=0,instrument='floor_tom')],
                   excluded_grid_positions=[dict(tick=0,instrument='high_tom')])])
    events=[dict(onset=0,instrument='floor_tom',velocity=1),
            dict(onset=0,instrument='high_tom',velocity=1)]
    rr,pp=grids(reference,events,2,grouped=True)
    assert rr==pp=={(1,0,'tom')}
