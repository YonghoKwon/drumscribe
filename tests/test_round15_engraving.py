"""Independent, authored MS4 geometries. Compare semantic changes and review flags separately."""
from fractions import Fraction
import xml.etree.ElementTree as ET

from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject

from backend.app.scores.importer import read_pdf
from backend.app.scores.notation import write_score
from scripts.round07_fixture import vector_pdf


def make_variant(tmp_path, name, old=None, new=None, repeated=False, include_parens=True):
    writer=PdfWriter(clone_from=PdfReader(vector_pdf(tmp_path/'source.pdf')))
    writer.add_metadata({'/Creator':'MuseScore Version: 4.6.0'})
    page=writer.pages[0]
    data=page.get_contents().get_data()
    # A pair of opposing cubic outlines around the snare at x=79.
    parens=b'77 196 m 75 194 75 191 77 189 c 76 191 76 194 77 196 c h f\n'
    parens+=b'92 196 m 94 194 94 191 92 189 c 93 191 93 194 92 196 c h f'
    if include_parens:
        data+=b'\n'+parens
    if old is not None:
        if old=='parentheses':old=parens
        assert data.count(old)==1
        data=data.replace(old,new)
    if repeated:
        for shift in (135, 270, 405):
            data += f'\nq 1 0 0 1 {shift} 0 cm\n'.encode() + parens + b'\nQ'
    stream=DecodedStreamObject()
    stream.set_data(data)
    page[NameObject('/Contents')]=writer._add_object(stream)
    path=tmp_path/(name+'.pdf')
    writer.write(path)
    return read_pdf(path)


def signature(bar):
    return sorted((h['nominal_start'],h['duration_quarters'],h['source_head'],h['source_step'],
                   h['voice'],h.get('ghost',False)) for h in bar['hits'])


def test_authored_pdf_mutations_and_clean_controls(tmp_path):
    baseline=make_variant(tmp_path,'baseline')
    clean=baseline['bars']
    assert all(not b['review'] for b in clean)
    target=b'BT /M 20 Tf 1 0 0 1 79 192.5 Tm <01> Tj ET'
    assert any(h.get('ghost') for h in clean[0]['hits'])
    mutations={'missing':(target,b''),'extra':(target,target+b'\n'+target),
               'parentheses':('parentheses',b''),'height':(target,target.replace(b'192.5',b'195')),
               'column':(target,target.replace(b'79 ',b'91 '))}
    for name,(old,new) in mutations.items():
        changed=make_variant(tmp_path,name,old,new)['bars']
        assert signature(changed[0])!=signature(clean[0]),name
        assert [signature(b) for b in changed[1:]]==[signature(b) for b in clean[1:]],name
    path=tmp_path/'roundtrip.musicxml'
    write_score(baseline,path)
    root=ET.parse(path)
    measure=root.find('.//part/measure')
    assert len(measure.findall("note/unpitched"))==len(clean[0]['hits'])
    assert len(measure.findall("note/notehead[@parentheses='yes']"))==1
    assert len(measure.findall("note/beam[.='begin']"))==2
    assert {n.text for n in measure.findall('note/voice')}=={'1'}
    assert all(Fraction(h['nominal_start'])==Fraction(h['played_start']) for h in clean[0]['hits'])


def test_printed_key_precedes_choices_and_answer_follows_visits():
    from copy import deepcopy
    from types import SimpleNamespace
    from backend.app.scores.engraving import printed_kit,kit_questions
    from backend.app.scores.importer import answer_mapping
    staff=dict(x0=20,x1=200,top=50,bottom=70,space=5)
    symbol=dict(code=0xe0a4,x=80,y=52.5,width=6)
    page=SimpleNamespace(extract_words=lambda:[
        dict(text='Legend',x0=26,x1=54,top=30,bottom=38),
        dict(text='Floor',x0=72,x1=94,top=72,bottom=78)])
    legend,rows=printed_kit(page,[staff],[symbol])
    assert legend=={1:'floor_tom'} and rows==[staff]
    head=dict(source_step=1,source_head='0xe0a4',source_xy=[80,52.5],instrument='high_tom')
    other={**head,'source_step':2}
    bar=dict(hits=[head,other],page=1,staff_rect=[20,50,200,70],tie_continuations=[dict(other)])
    score=dict(bars=[bar,deepcopy(bar)])
    score['questions']=kit_questions(score['bars'],legend)
    assert [q['id'] for q in score['questions']]==['tom_2']
    answer_mapping(score,'tom_2','high_tom')
    for b in score['bars']:
        assert [h['instrument'] for h in b['hits']]==['floor_tom','high_tom']
        assert b['tie_continuations'][0]['instrument']=='high_tom'


def test_missing_ghost_with_repeated_or_small_heads(tmp_path):
    baseline = make_variant(tmp_path, 'repeated', repeated=True)
    assert all(not b['review'] for b in baseline['bars'])
    changed = make_variant(tmp_path, 'removed', 'parentheses', b'', repeated=True)
    assert [bool(b['review']) for b in changed['bars']] == [True, False, False, False]
    assert any('같은 패턴' in r['reason'] for r in changed['bars'][0]['review'])
    small = make_variant(tmp_path, 'small', b'/M 20 Tf 1 0 0 1 79 192.5',
                         b'/M 14 Tf 1 0 0 1 82.6 192.5', include_parens=False)
    head = next(h for h in small['bars'][0]['hits'] if h['source_xy'][0] == 82.6 and h['instrument'] == 'snare')
    assert not head.get('ghost')
    assert any('작은 음표' in r['reason'] for r in small['bars'][0]['review'])
