from evaluation.metrics.diagnostics import confusion
from evaluation.metrics.summary import event_counts, aggregate


def event(time, label, velocity=100):
    return {'onset': time, 'instrument': label, 'velocity': velocity}


def test_confusion_reserves_scored_matches_then_explains_residuals():
    refs = [event(1, 'snare'), event(2, 'open_hat'), event(3, 'kick')]
    ests = [event(.98, 'kick'), event(1.01, 'snare'), event(2.02, 'closed_hat'), event(4, 'kick')]
    matrix = confusion(refs, ests, detail=True)
    assert matrix['snare'] == {'snare': 1}
    assert matrix['open_hat'] == {'closed_hat': 1}
    assert matrix['kick'] == {'no_prediction': 1}
    assert matrix['no_reference'] == {'kick': 2}


def test_velocity_reference_column_keeps_all_predictions_and_full_gate_counts():
    refs = [event(1, 'kick', 31), event(2, 'kick', 32)]
    ests = [event(1, 'kick'), event(2, 'kick')]
    full = aggregate([event_counts(refs, ests)])
    info = aggregate([event_counts([e for e in refs if e['velocity'] >= 32], ests)])
    assert full['micro']['f1'] == 1
    assert full['micro']['reference'] == 2
    assert info['micro']['tp'] == 1 and info['micro']['fp'] == 1
    assert info['micro']['f1'] == 2/3
