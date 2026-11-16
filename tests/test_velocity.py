from evaluation.velocity import recall_bands


def event(onset, velocity, instrument='kick'):
    return {'onset': onset, 'velocity': velocity, 'instrument': instrument}


def test_velocity_bands_do_not_reuse_predictions_or_exclude_weak_hits():
    refs = [event(1, 31), event(1.03, 32), event(2, 63), event(3, 64),
            event(4, 95), event(5, 96), event(6, 127), event(7, 0)]
    estimates = [event(1.02, 100), event(2.05, 100), event(3.051, 100), event(4, 100),
                 event(5, 100, 'snare'), event(6, 100), event(7, 100)]
    result = recall_bands(refs, estimates)
    assert result == {'0~31': {'reference': 2, 'tp': 2}, '32~63': {'reference': 2, 'tp': 1},
                      '64~95': {'reference': 2, 'tp': 1}, '96~127': {'reference': 2, 'tp': 1}}
