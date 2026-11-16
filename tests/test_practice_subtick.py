from backend.app.practice.compare import compare


def test_practice_retains_two_32nd_attacks_in_one_sixteenth_cell():
    score=[]
    for bar in range(8):
        for tick in range(0,16,2):score.append(dict(grid_tick=bar*16+tick,instrument='closed_hat'))
        for tick in (0,8):score.append(dict(grid_tick=bar*16+tick,instrument='kick'))
        for tick in (4,12):score.append(dict(grid_tick=bar*16+tick,instrument='snare'))
        score.append(dict(grid_tick=bar*16+12,instrument='snare',subtick=1))
    played=[dict(onset=3+(e['grid_tick']+e.get('subtick',0)/2)*.125,instrument=e['instrument']) for e in score]
    result=compare(score,120,played)
    assert result['summary']['ok']==len(score)
    assert result['summary']['extra']==result['summary']['missed']==0
    assert sum(n['grid_tick']%1==.5 for n in result['notes'])==8
