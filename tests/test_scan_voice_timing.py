from backend.app.scores.scan_printed import align_voices


def test_scan_alignment_moves_notated_and_played_times_together():
    primary = dict(time_signature='4/4', duration_valid=True,
                   rhythm=[dict(x=10,position='0'),dict(x=30,position='2')])
    secondary = dict(duration_valid=False, review=[],
                     rhythm=[dict(x=30,position='0',duration='1')],
                     hits=[dict(group_x=30, nominal_start='0', played_start='0', tick=0),
                           dict(source_xy=[30, 5], tick=0)],
                     tie_continuations=[dict(group_x=30,nominal_start='0',played_start='0',tick=0)])
    align_voices(dict(space=5), [(1,primary),(2,secondary)])
    assert secondary['rhythm'][0]['position'] == '2'
    assert secondary['hits'][1]['tick'] == 8
    for hit in [secondary['hits'][0],*secondary['tie_continuations']]:
        assert (hit['nominal_start'],hit['played_start'],hit['tick']) == ('2','2',8)
