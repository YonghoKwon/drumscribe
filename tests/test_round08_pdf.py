"""Self-authored geometry checks for document mapping, ties and titles."""
from copy import deepcopy
from fractions import Fraction
from backend.app.scores.importer import _score_mapping, answer_mapping, _cross_bar_ties, _beam_count
from backend.app.scores.routes import display_filename

def bar(hits):
    return dict(hits=hits,text='',time_signature='4/4',staff_rect=[0,10,100,30])

def hit(step,tick=0,instrument='closed_hat',xy=None,duration='1'):
    return dict(source_head='0xe0a9',source_step=step,tick=tick,instrument=instrument,
                source_xy=xy or [20,10+step*2.5],duration_quarters=duration)

def test_document_mapping_and_one_answer():
    bars=[bar([hit(-1),hit(0),hit(-1,instrument='open_hat')])]
    mapping,questions=_score_mapping(bars)
    assert not questions and [h['instrument'] for h in bars[0]['hits']]==['closed_hat','ride','open_hat']
    bars=[bar([hit(0)]),bar([hit(0)])]
    mapping,questions=_score_mapping(bars)
    assert len(questions)==1 and mapping['basis']=='default'
    score=dict(bars=bars,questions=questions)
    answer_mapping(score,'x_top','ride')
    assert all(b['hits'][0]['instrument']=='ride' for b in bars)
    assert questions[0]['answer']=='ride'

def test_cross_bar_tie_and_different_pitch_slur():
    left=bar([hit(0,12,xy=[85,10])]);right=bar([hit(0,xy=[20,10])])
    right['tie_shapes']=[dict(rect=[0,11,20,11])]
    _cross_bar_ties([left,right])
    assert right['hits']==[] and right['tie_continuations'][0]['cross_bar']
    right=bar([hit(-1,xy=[20,7.5])]);right['tie_shapes']=[dict(rect=[0,8,20,8])]
    _cross_bar_ties([left,right]);assert len(right['hits'])==1

def test_korean_multipart_names():
    name='한글 악보.pdf'
    assert display_filename(name)==name
    for encoding in ('utf-8','cp949'):
        assert display_filename(name.encode(encoding).decode('latin-1'))==name
    assert display_filename('../../'+name)==name
    assert display_filename('score.pdf')=='score.pdf'

def test_tremolo_crossing_is_not_a_beam():
    class Page:
        curves=[dict(fill=True,width=6,pts=[(7,10),(13,8),(13,10),(7,12)],x0=7,x1=13)]
        rects=[]
    assert _beam_count(Page(),dict(x0=10,top=5,bottom=20),5)==0
