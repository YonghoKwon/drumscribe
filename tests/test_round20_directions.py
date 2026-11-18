from fractions import Fraction

import pytest

from scripts.round16b_compare import compare_bar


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
