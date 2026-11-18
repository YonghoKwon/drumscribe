from copy import deepcopy

from backend.app.scores.importer import answer_mapping
from backend.app.scores.interpretation import prepare_questions


def test_small_cross_answer_survives_reselection_and_kit_change():
    small = dict(source_head='0xe0a9', source_step=-2, instrument='ride', tick=0, small_head=True)
    regular = dict(source_head='0xe0a9', source_step=-2, instrument='ride', tick=2)
    bar = dict(hits=[small, regular], source_measure=1, review=[])
    questions = []
    prepare_questions([bar], questions, {}, False)
    score = dict(bars=[bar, deepcopy(bar)], questions=questions)
    answer_mapping(score, 'cue_cross', 'normal_size')
    answer_mapping(score, 'kit_0xe0a9_-2', 'crash')
    for visit in score['bars']:
        assert not visit['hits'][0]['small_head']
        assert [h['instrument'] for h in visit['hits']] == ['crash', 'crash']
    answer_mapping(score, 'cue_cross', 'cue_size')
    assert all(b['hits'][0]['small_head'] and 'small_head' not in b['hits'][1] for b in score['bars'])


def test_open_text_after_tom_fill_has_independent_answer():
    hat = dict(instrument='open_hat', source_head='0xe0a9', source_step=-1,
               before_open_text=True, tick=2)
    bars = [dict(hits=[deepcopy(hat)], review=[], source_measure=1),
            dict(hits=[dict(instrument='floor_tom', source_step=5, tick=0)], review=[], source_measure=2),
            dict(hits=[deepcopy(hat)], review=[], source_measure=3)]
    questions = []
    prepare_questions(bars, questions, {}, False)
    score = dict(bars=bars, questions=questions)
    answer_mapping(score, 'open_text_scope', 'from_text')
    answer_mapping(score, 'fill_open_text_scope', 'persistent')
    assert [b['hits'][0]['instrument'] for b in bars] == ['closed_hat', 'floor_tom', 'open_hat']
