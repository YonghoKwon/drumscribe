from scripts.round08_reference import union_times,selected_time

def reference(bpms):
    return dict(bpm=120,first_downbeat_seconds=1.,time_signature='4/4',selected_measures=[1,2],
                bars=[dict(number=i+1,bpm=b,hits=[dict(tick=0,instrument='kick'),dict(tick=8,instrument='snare')]) for i,b in enumerate(bpms)])

def test_constant_clock_coordinates():
    ref=reference([120,120])
    assert union_times(ref)==[1,2,3,4]
    assert selected_time(ref,3.5) and not selected_time(ref,5.1)

def test_declared_tempo_changes_are_truth_coordinates_only():
    ref=reference([120,60])
    assert union_times(ref)==[1,2,3,5]
    assert selected_time(ref,6.9) and not selected_time(ref,7)
