from types import SimpleNamespace

import pytest

from backend.app.scores.articulation import assign_articulations
from backend.app.scores.importer import _cross_bar_ties, _read_bar
from scripts.round16b_compare import compare_rests


@pytest.mark.parametrize('short_beam', [False, True])
@pytest.mark.parametrize('count,codes,expected', [
    (3, [0xE4E5,0xE4E6], ['2/3','1/3']),
    (6, [0xE4E6,0xE4E7,0xE4E7,0xE4E7,0xE4E7], ['1/3','1/6','1/6','1/6','1/6']),
])
def test_mixed_bracket_preserves_printed_numeral_with_rests(count,codes,expected,short_beam):
    staff=dict(space=5,x0=10,x1=90,top=50,bottom=70)
    def half(left,right):
        return dict(x0=left,x1=right,top=32,bottom=37,width=right-left,height=5,
                    fill=False,path=[('m',),('l',),('l',)])
    page=SimpleNamespace(page_number=1,height=300,retain_notation=True,rects=[],lines=[],
        curves=[half(18,45),half(52,82)],
        chars=[dict(text=str(count),x0=46,x1=51,top=26,bottom=34,matrix=(1,0,0,1,46,266))])
    if short_beam:
        page.curves.append(dict(x0=41,x1=58,top=38,bottom=40,width=17,height=2,fill=True,path=[]))
    symbols=[dict(code=code,x=20+i*60/(len(codes)-1),y=60,size=20,width=5)
             for i,code in enumerate(codes)]
    bar=_read_bar(page,staff,symbols,-1,'4/4')
    assert [r['duration'] for r in bar['rhythm']]==expected
    assert [r['tuplet_count'] for r in bar['rhythm']]==[count]*len(codes)
    assert [bar['rhythm'][i]['tuplet_mark'] for i in (0,-1)]==['start','stop']


def test_marcato_and_staccato_belong_to_the_upper_voice():
    staff=dict(space=5,x0=10,x1=80,top=50,bottom=70)
    upper=dict(voice=1,group_x=30,source_xy=[30,50])
    lower=dict(voice=2,group_x=30,source_xy=[30,65])
    marcato=dict(x0=30,x1=35,top=38,bottom=44,width=5,height=6,pts=[(30,44),(32.5,38),(35,44)],
                 path=[('m',),('l',),('l',)])
    bar=dict(hits=[upper,lower],symbols=[dict(code=0xE4A2,x=31,y=47,width=2)],review=[])
    assign_articulations(SimpleNamespace(curves=[marcato]),staff,bar)
    assert set(upper['articulations'])=={'^','staccato'}
    assert 'articulations' not in lower


def test_change_of_hat_state_across_system_tie():
    def note(x,y,tick,kit):
        return dict(source_xy=[x,y],source_step=-1,source_head='0xe0a9',
                    instrument=kit,tick=tick,duration_quarters='1')
    a=dict(page=1,time_signature='4/4',staff_rect=[0,10,60,30],hits=[note(50,7.5,12,'closed_hat')])
    b=dict(page=2,time_signature='4/4',staff_rect=[0,40,60,60],review=[],
           hits=[note(19,37.5,0,'open_hat')],tie_shapes=[dict(rect=[3,39,18,39])])
    _cross_bar_ties([a,b])
    assert a['hits'][0]['tie_start'] and not b['hits']
    assert b['tie_continuations'][0]['new_attack'] is False


def test_two_beat_measure_rest_keeps_whole_rest_shape():
    row=dict(voice=1,position='0',heads=0,duration='2',base_duration='4')
    target=dict(rests=[dict(voice='up',nominal='0',written_beats='2',written_value='whole measure rest')])
    assert compare_rests(dict(rhythm=[row]),target)
    assert not compare_rests(dict(rhythm=[dict(row,base_duration='2')]),target)
