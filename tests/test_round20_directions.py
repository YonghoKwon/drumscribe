from fractions import Fraction

import pytest

from scripts.round16b_compare import compare_bar, measures_with_hand_directions


@pytest.mark.parametrize("hands, matches", [
    ([("L", "1/2")], True),
    ([], False),
    ([("L", "1/2"), ("L", "1/2")], False),
    ([("R", "1/2")], False),
    ([("L", "1")], False),
])
def test_hand_direction_requires_exact_label_time_and_multiplicity(hands, matches):
    bar = dict(time_signature="4/4", rhythm=[], hits=[], hand_directions=[
        dict(text=text, nominal=position) for text, position in hands])
    target = dict(meter="4/4", heads=[], rests=[],
                  hand_directions=[("L", Fraction(1, 2), Fraction(1, 2))])
    assert (compare_bar(bar, target)[1] == "exact") is matches


def test_grouped_hand_direction_uses_reference_columns_and_both_endpoints():
    measure = dict(source_bar=1, heads=[dict(nominal=t, grace_to=None) for t in ("1", "1", "3/2", "7/4")])
    direction = dict(text="R L R", **{"from": [1, "1"], "through": [1, "7/4"]})
    ref = dict(measures=[measure], directions=[direction])
    expected = [(letter, Fraction(t), Fraction(t)) for letter, t in zip("RLR", ("1", "3/2", "7/4"))]
    assert measures_with_hand_directions(ref)[0]["hand_directions"] == expected
    for first, last in [("0", "7/4"), ("1", "2"), ("1", "3/2")]:
        direction.update({"from": [1, first], "through": [1, last]})
        assert measures_with_hand_directions(ref)[0]["hand_directions"] == [
            ("R L R", Fraction(first), Fraction(last))]
