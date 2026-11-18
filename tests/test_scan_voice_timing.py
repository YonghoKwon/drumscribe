from backend.app.scores.scan_printed import align_voices, grace_candidate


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


def test_overlapping_alignment_does_not_modify_either_onset():
    anchor=dict(duration_valid=True,time_signature='4/4',
                rhythm=[dict(x=10,position='0'),dict(x=20,position='1')])
    other=dict(duration_valid=False,review=[],hits=[],
               rhythm=[dict(x=10,position='0',duration='2'),dict(x=20,position='2',duration='1')])
    align_voices(dict(space=5),[(1,anchor),(2,other)])
    assert [r['position'] for r in other['rhythm']]==['0','2']
    assert not other['duration_valid']


def test_short_stem_retry_preserves_original_candidate():
    heads=[dict(code=0xe0a9,x=x,y=30,width=4,size=20) for x in (20,30)]
    stems=[dict(x0=24,bottom=30,height=11),dict(x0=34,bottom=30,height=22)]
    retry=grace_candidate(heads,stems,5)
    assert retry[0]['scan_grace'] and retry[1] is heads[1]
    assert 'scan_grace' not in heads[0]
    assert grace_candidate(heads,stems[:1],5) is None
