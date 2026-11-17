"""Independent, self-authored engraving evidence; no private score fixtures."""
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace
from backend.app.scores.importer import _head_duration, _stems, _beam_count, _instrument, unfold
from backend.app.scores.musescore4 import align_voices, apply_mapping, multirest, signature_symbols, directions, bracket_tuplets, prepare_page


STAFF=dict(x0=0,x1=200,top=50,bottom=70,space=5)


def test_short_stem_and_compound_sloping_beams():
    stem=dict(x0=16,x1=16,top=35,bottom=40,width=0,height=5)
    page=SimpleNamespace(musescore4=True,lines=[stem],rects=[],curves=[
        dict(fill=True,width=30,x0=16,x1=46,pts=[(16,35),(46,38),(46,40.5),(16,37.5),(16,35)])])
    assert _stems(page,STAFF)==[stem]
    head=dict(x=10,y=41,width=6,code=0xE0A4)
    assert _head_duration(page,[head],[],[stem],5)[0]==F(1,2)
    # A down-flag near a tall up-stem is not attached to its top endpoint.
    wrong=dict(code=0xE243,x=16,y=39)
    assert _head_duration(page,[head],[wrong],[stem],5)[0]==F(1,2)


def test_music_multirest_count_is_not_meter_and_courtesy_is_not_active():
    digits=[dict(code=0xE084,x=10,y=55),dict(code=0xE084,x=10,y=65),
            dict(code=0xE088,x=100,y=45),dict(code=0xE082,x=195,y=55),dict(code=0xE084,x=195,y=65)]
    assert signature_symbols(digits,STAFF)==digits[:2]
    page=SimpleNamespace(lines=[dict(x0=30,x1=180,width=150,height=0,top=60,bottom=60),
        *[dict(x0=x,x1=x,width=0,height=10,top=55,bottom=65) for x in (30,180)]])
    assert multirest(page,STAFF,digits)==8


def voice(rhythm, valid):
    return dict(rhythm=[dict(x=x,position=str(p),duration=str(d),voice=2,heads=1,beams=0) for x,p,d in rhythm],
        time_signature='4/4',duration_quarters=str(sum(F(str(d)) for _,_,d in rhythm)),duration_valid=valid,
        hits=[dict(tick=float(F(str(p))*4),source_xy=[x,65]) for x,p,_ in rhythm],review=[dict(reason='음길이 합이 박자표와 달라요')])


def test_sparse_voice_uses_columns_and_preserves_subdivision_and_silent_gaps():
    anchor=voice([(10,0,1),(30,1,1),(60,2,1),(100,3,1)],True)
    lower=voice([(10,0,'3/4'),(23,'3/4','1/4'),(60,1,1)],False)
    align_voices([(1,anchor),(2,lower)],5)
    assert lower['duration_valid'] and [h['tick'] for h in lower['hits']]==[0,3,8]
    assert lower['printed_duration_quarters']=='2'
    assert sum(F(g['duration']) for g in lower['implicit_rests'])==2
    bad=voice([(10,0,3),(30,3,1)],False)
    align_voices([(1,anchor),(2,bad)],5)
    assert not bad['duration_valid']  # printed durations overlap: never pad to PASS
    both_short=[voice([(10,0,1)],False),voice([(10,0,1)],False)]
    align_voices(list(enumerate(both_short,1)),5)
    assert not any(b['duration_valid'] for b in both_short)


def cymbal(x):
    return dict(instrument='closed_hat',source_xy=[x,48],voice=1)


def test_one_note_direction_and_bounded_arrow_passage():
    bars=[dict(hits=[cymbal(10),cymbal(30)],symbols=[],text='',
        cymbal_directions=[dict(instrument='open_hat',x=10,persistent=False)]),
        dict(hits=[cymbal(10)],symbols=[],text=''),
        dict(hits=[cymbal(10),cymbal(30)],symbols=[],text='',
        cymbal_directions=[dict(instrument='ride',x=10,persistent=True)]),
        dict(hits=[cymbal(10)],symbols=[],text=''),
        dict(hits=[cymbal(10)],symbols=[],text='',section='Verse 2')]
    apply_mapping(bars)
    assert [[h['instrument'] for h in b['hits']] for b in bars]==[
        ['open_hat','closed_hat'],['closed_hat'],['ride','ride'],['ride'],['closed_hat']]


def test_positioned_navigation_above_below_and_left_of_staff():
    def text(word,x,y):
        return [dict(text=t,x0=x+i*3,x1=x+(i+1)*3,top=y,bottom=y+5) for i,t in enumerate(word)]
    page=SimpleNamespace(height=300,chars=[*text('To Coda',140,35),*text('D.S. al Coda',140,75),
        dict(text=chr(0xE048),x0=-5,width=6,size=20,matrix=[1,0,0,1,-5,185])])
    staffs=[STAFF,{**STAFF,'top':130,'bottom':150}];bars=[{},{}]
    directions(page,staffs,bars)
    assert bars[0]['to_coda'] and bars[0]['dal_segno'] and bars[0]['al_coda']
    assert bars[1]['coda']
    assert unfold([{'segno':True},{'to_coda':True},{'dal_segno':True,'al_coda':True},{'coda':True}])==[0,1,2,0,1,3]


def test_split_hooked_triplet_bracket_requires_three_members():
    page=SimpleNamespace(height=300,chars=[dict(text='3',x0=35,x1=40,matrix=[1,0,0,1,35,265])],lines=[
        dict(x0=10,x1=32,width=22,height=0,top=32,bottom=32),
        dict(x0=43,x1=65,width=22,height=0,top=32,bottom=32),
        dict(x0=10,x1=10,width=0,height=3,top=32,bottom=35)])
    groups=[dict(x=x) for x in (10,35,60)]
    assert bracket_tuplets(page,STAFF,groups)==[(9.9,60.1,F(2,3))]
    assert bracket_tuplets(page,STAFF,groups[:2])==[]


def test_compound_beam_contours_are_split_without_cutting_curves():
    class Page:
        rects=[]
        objects={'curve':[dict(fill=True,path=[('m',(0,0)),('l',(20,2)),('l',(20,4)),('l',(0,2)),('h',),
            ('m',(0,4)),('l',(20,6)),('l',(20,8)),('l',(0,6)),('h',)])]}
        @property
        def curves(self):return getattr(self,'_objects',self.objects)['curve']
    prepared=prepare_page(Page())
    assert len(prepared.curves)==2
    assert _beam_count(prepared,dict(x0=0,top=0,bottom=25),5)==2


def test_musescore4_default_instruments_keep_legacy_mapping_separate():
    def h(step,code=0xE0A4,ms4=True):return dict(code=code,y=50+step*2.5,musescore4=ms4)
    assert [_instrument(h(n),STAFF,-1) for n in (0,1,2,3,4,5,6,7,8)]==[
        'high_tom','mid_tom','mid_tom','snare','floor_tom','floor_tom','floor_tom','kick','kick']
    old={**h(1),'musescore4_version':(4,1)}
    assert _instrument(old,STAFF,-1)=='mid_tom'
    assert _instrument({**old,'y':55},STAFF,-1)=='floor_tom'
    assert _instrument(h(-2,0xE0A9),STAFF,-1)=='crash'
    assert _instrument(h(-1,0xE0B3),STAFF,-1)=='open_hat'
    assert _instrument(h(-1,0xE0B3,False),STAFF,-1)=='crash'
    assert _instrument(h(0,0xE0DB),STAFF,-1)=='ride_bell'


def test_self_authored_pdf_dispatches_ms4_and_retains_meter(tmp_path):
    from scripts.round07_fixture import vector_pdf
    from pypdf import PdfReader,PdfWriter
    from backend.app.scores.importer import read_pdf
    source=vector_pdf(tmp_path/'own.pdf');writer=PdfWriter(clone_from=PdfReader(source))
    writer.add_metadata({'/Creator':'MuseScore Version: 4.1.1'})
    target=tmp_path/'own-ms4.pdf'
    with target.open('wb') as f:writer.write(f)
    result=read_pdf(target)
    assert len(result['bars'])==4 and result['time_signature']=='4/4'
    assert all(b['duration_valid'] for b in result['bars'])
    assert result['mapping']['basis'].startswith('MuseScore 4')
    assert all(sum(h['instrument']=='closed_hat' for h in b['hits'])==8 for b in result['bars'])
