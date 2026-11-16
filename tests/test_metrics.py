from evaluation.metrics.onsets import counts, scores
from backend.app.notation.instruments import ADT_PITCH, GM_PITCH


def test_fixed_50ms_inclusive_and_outside_window():
    assert counts([1.0], [1.05])['tp'] == 1
    assert counts([1.0], [1.050001])['tp'] == 0


def test_one_to_one_does_not_reuse_reference():
    result = counts([1.0], [.98, 1.01])
    assert (result['tp'], result['fp'], result['fn']) == (1, 1, 0)


def test_matching_maximum_cardinality_and_false_negatives():
    assert counts([.0, .08], [.04,.12])['tp'] == 2
    result = counts([0,1,2], [1])
    assert scores(result)['f1'] == .5
    assert scores(counts([], []))['f1'] == 0


def test_custom_pitches_are_not_mistaken_for_general_midi():
    assert ADT_PITCH[46] == 'crash'
    assert GM_PITCH[46] == 'open_hat'
    assert ADT_PITCH[48] == 'ride'
    assert GM_PITCH[48] == 'mid_tom'
