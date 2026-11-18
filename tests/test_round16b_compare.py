from copy import deepcopy
from fractions import Fraction

import pytest

from scripts.round16b_compare import compare_bar, evaluate, fraction


def fixture():
    bar = dict(source_measure=1, time_signature="4/4", review=[],
               rhythm=[dict(voice=1, x=20, dots=0, base_duration="1/2", tuplet_count=3)],
               hits=[dict(voice=1, group_x=20, nominal_start="2/3", tick=2.6666666666666665,
                          source_step=-1, instrument="crash", source_head="0xe0b3", duration_quarters="1/3")])
    head = dict(voice="up", nominal="2/3", written_beats="1/3", staff_step=9,
                conventional="크래시", head_shape="circled_x", marks=[], parenthesized=False,
                written_value="eighth (3:2)", grace_to=None, tie=None)
    return bar, dict(source_bar=0, meter="4/4", heads=[head])


def test_rational_clock_shape_voice_and_written_value():
    bar, ref = fixture()
    assert compare_bar(bar, ref) == ("exact", "exact")
    ref["heads"][0]["voice"] = "down"
    assert compare_bar(bar, ref) == ("exact", "voice/value")
    assert fraction("2/3") == Fraction(2, 3)
    with pytest.raises(ValueError):
        fraction(2/3)


def test_ambiguous_reference_still_detects_wrong_mark_and_multiplicity():
    bar, ref = fixture()
    ref["heads"][0]["conventional"] = "크래시 또는 라이드"
    assert compare_bar(bar, ref) == ("ambiguous instrument", "ambiguous instrument")
    ref["heads"][0]["marks"] = ["+"]
    assert compare_bar(bar, ref) == ("ambiguous instrument", "tie/marks")
    ref["heads"].append(deepcopy(ref["heads"][0]))
    assert compare_bar(bar, ref) == ("position/onset", "position/onset")


def test_repeated_visits_preserve_unknowns_and_meter():
    bar, ref = fixture()
    score = dict(bpm=110, written_measure_count=1, bars=[bar, deepcopy(bar)])
    ref["heads"][0]["conventional"] = "크래시 또는 라이드"
    target = dict(bpm=110, play_order=[0,0], measures=[ref])
    result = evaluate(score, target)
    assert result["unknown_auto"] == [1,2] and result["notation"] == 0
    score["bars"][1]["bpm"] = 111
    assert not evaluate(score, target)["p1"]


def test_scoped_scan_question_only_covers_its_printed_instrument():
    from scripts.round_s6_measure import question_covers
    bar, ref = fixture()
    q = dict(id='kit_ring',step=-1,head='0xe0b3',choices=['crash','open_hat','as_read'])
    ref['heads'][0]['conventional'] = '크래시 또는 오픈 하이햇'
    assert question_covers(bar,ref,[q])
    assert not question_covers(bar,ref,[dict(q,choices=['crash','ride'])])
    assert not question_covers(bar,ref,[dict(q,step=0)])
    ref['heads'][0]['marks'] = ['+']
    assert not question_covers(bar,ref,[q])
    assert bar['hits'][0]['instrument']=='crash' and 'answer' not in q

