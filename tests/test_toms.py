import numpy as np
from backend.app.pipeline.toms import reassign,TOMS

def test_three_tonal_groups_keep_attacks_and_order_by_frequency():
    events=[{'onset':float(i),'instrument':'floor_tom','model_pitch':41,'velocity':50} for i in range(9)]
    frequencies=[90.]*3+[180.]*3+[360.]*3
    result=reassign(events,frequencies,'spectral3')
    assert [e['instrument'] for e in result]==['floor_tom']*3+['mid_tom']*3+['high_tom']*3
    assert [{k:v for k,v in e.items() if k!='instrument'} for e in result]==[{k:v for k,v in e.items() if k!='instrument'} for e in events]
    assert events[0]['instrument']=='floor_tom'

def test_two_tom_recording_does_not_invent_middle_and_sparse_is_unchanged():
    events=[{'onset':i,'instrument':'floor_tom' if i<4 else 'high_tom'} for i in range(8)]
    result=reassign(events,[90.]*4+[300.]*4,'spectral_adaptive')
    assert [e['instrument'] for e in result]==[e['instrument'] for e in events]
    assert not any(e['instrument']=='mid_tom' for e in result)
    assert reassign(events[:2],[90.,300.],'spectral_adaptive')==events[:2]
    assert reassign(events,[float('nan')]*8,'spectral_adaptive')==events
