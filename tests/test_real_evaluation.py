"""Real-score diagnostics keep strict scoring and residual attribution separate."""
from evaluation.real import assess, errors, grids


def test_error_partition_does_not_forgive_wrong_class_or_shift():
    reference = {(1,0,'kick'), (1,4,'snare'), (1,8,'open_hat'), (1,12,'crash')}
    prediction = {(1,0,'kick'), (1,5,'snare'), (1,8,'closed_hat'), (2,0,'ride')}
    result = errors(reference, prediction)
    assert result['exact_tp'] == 1
    assert result['misclassified'] == 1
    assert result['confusion'] == {'open_hat->closed_hat': 1}
    assert result['one_tick_shift'] == 1
    assert result['missed'] == result['false_positive'] == 1
    assert result['raw_fn'] == result['raw_fp'] == 3


def test_reference_clock_preroll_and_fill_partition_are_independent_of_product():
    reference = dict(song='cheongrok', bpm=120, first_downbeat_seconds=1,
                     selected_measures=[1,2], bars=[
                         dict(number=1,fill=False,hits=[dict(tick=0,instrument='kick')]),
                         dict(number=2,fill=True,hits=[dict(tick=0,instrument='open_hat')])])
    events = [dict(onset=.5,instrument='kick',velocity=1),
              dict(onset=1,instrument='kick',velocity=1),
              dict(onset=3,instrument='closed_hat',velocity=1)]
    rr, pp = grids(reference,events,4)
    assert rr == {(1,0,'kick'),(2,0,'open_hat')}
    assert pp == {(1,0,'kick'),(2,0,'closed_hat')}
    result = assess(reference,dict(events=events,duration=4))
    assert result['grid_f1']['hat']['f1'] == 1
    assert result['grid_f1']['open_hat']['f1'] == 0
    assert result['partitions']['ordinary']['micro']['f1'] == 1
    assert result['partitions']['fill']['micro']['f1'] == 0
    assert result['all_micro']['f1'] == .5


def test_round02_generic_hat_reference_preserves_original_family_contract():
    reference=dict(bpm=120,first_downbeat_seconds=0,selected_measures=[1],
                   bars=[dict(number=1,hits=[dict(tick=0,instrument='hat')],uncertain=[])])
    raw=dict(duration=1,events=[dict(onset=0,instrument='open_hat',velocity=1)])
    result=assess(reference,raw)
    assert result['all_micro']['f1']==result['grid_f1']['hat']['f1']==1
    assert result['grid_f1']['closed_hat']['f1'] is None
    assert result['grid_f1']['open_hat']['f1'] is None
