from types import SimpleNamespace

from backend.app.scores.articulation import assign_articulations
from backend.app.scores.importer import _cross_bar_ties


def test_cross_bar_curve_checks_start_and_requires_unique_pair():
    def hit(x, tick):
        return dict(source_xy=[x, 20], source_step=4, instrument='snare',
                    voice=1, tick=tick, duration_quarters='1')

    for xs, accepted in (([45], False), ([55, 56], False), ([55], True)):
        previous=dict(page=1, staff_rect=[0,10,60,30], time_signature='4/4',
                      hits=[hit(x,12) for x in xs])
        current=dict(page=1, staff_rect=[60,10,120,30], hits=[hit(68,0)], review=[],
                     tie_shapes=[dict(rect=[59.9,20,68,23], ends=[[59.9,20],[68,20]])])
        _cross_bar_ties([previous,current])
        assert bool(current.get('tie_continuations')) == accepted
        assert bool(current['review']) != accepted


def test_accents_on_equidistant_heads_request_review():
    notes=[dict(source_xy=[x,50], group_x=x, voice=1, source_head='0xe0a4') for x in (27,31)]
    bar=dict(hits=notes,symbols=[dict(code=0xE4A0,x=30.75,y=45,width=2)],review=[])
    staff=dict(space=5,x0=10,x1=80,top=50,bottom=70)
    assign_articulations(SimpleNamespace(curves=[]),staff,bar)
    assert any('여럿' in r['reason'] for r in bar['review'])
