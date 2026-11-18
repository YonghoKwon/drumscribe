from copy import deepcopy

from backend.app.scores.importer import answer_mapping
from backend.app.scores.interpretation import prepare_questions


def test_document_answers_survive_repeats_and_reselection():
    notes = [dict(source_head='0xe0a9', source_step=-3, instrument='china', tick=0),
             dict(source_head='0xe0a9', source_step=-1, instrument='closed_hat',
                  hat_marks=['○','+'], tick=0)]
    bar = dict(hits=notes, review=[])
    bars = [bar, deepcopy(bar)]
    questions = []
    prepare_questions(bars,questions,{},True)
    score = dict(bars=bars,questions=questions)
    assert len(questions) == 2
    answer_mapping(score,'double_control','open_hat')
    answer_mapping(score,'kit_0xe0a9_-3','crash')
    answer_mapping(score,'double_control','closed_hat')
    for b in bars:
        assert [h['instrument'] for h in b['hits']] == ['crash','closed_hat']
        assert b['hits'][1]['hat_marks'] == ['○','+']
        assert not b['review']
