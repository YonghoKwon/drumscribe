"""Real vector extraction + revision API, using self-authored PDF only."""
import time
import xml.etree.ElementTree as ET
from scripts.round07_fixture import vector_pdf
from backend.app.scores.importer import read_pdf, unfold, UnsupportedPDF
from backend.app.scores.notation import write_score
from backend.app.scores import service
import pytest


def test_vector_structure_and_notation(tmp_path):
    pdf=vector_pdf(tmp_path/'own.pdf');data=read_pdf(pdf,tmp_path/'pages')
    assert len(data['bars'])==4 and data['bpm']==120 and data['time_signature']=='4/4'
    assert all(b['duration_valid'] for b in data['bars'])
    assert all(len(b['hits'])==12 for b in data['bars'])
    assert (tmp_path/'pages/page-1.png').is_file()
    xml=tmp_path/'score.musicxml';write_score(data,xml)
    for m in ET.parse(xml).findall('part/measure'):
        for voice in ('1','2'):
            assert sum(int(n.findtext('duration','0')) for n in m.findall('note') if n.findtext('voice')==voice and n.find('chord') is None and n.find('grace') is None)==4*96


def test_repeat_interpreter():
    assert unfold([{}, {'repeat_start':True}, {'repeat_end':True}, {}])==[0,1,2,1,2,3]


def test_self_authored_tie_preserves_continuation_without_double_attack(tmp_path):
    data=read_pdf(vector_pdf(tmp_path/'tie.pdf',tie=True));bar=data['bars'][0]
    assert len(bar['hits'])==11
    assert len(bar['tie_continuations'])==1
    assert bar['tie_continuations'][0]['new_attack'] is False
    assert bar['review']


def test_endings_da_capo_dal_segno_coda_and_fine():
    assert unfold([{'repeat_start':True},{},{'ending':[1],'repeat_end':True},{'ending':[2]}])==[0,1,2,0,1,3]
    assert unfold([{}, {'fine':True}, {'da_capo':True}])==[0,1,2,0,1]
    assert unfold([{}, {'segno':True}, {'to_coda':True}, {'dal_segno':True,'al_coda':True},{'coda':True},{}])==[0,1,2,3,1,2,4,5]


def test_bitmap_pdf_is_explicitly_unsupported(tmp_path):
    from pypdf import PdfWriter
    writer=PdfWriter();writer.add_blank_page(600,300)
    target=tmp_path/'blank.pdf'
    with target.open('wb') as f:writer.write(f)
    with pytest.raises(UnsupportedPDF,match='이 PDF는 자동으로 읽을 수 없어요'):read_pdf(target)


def test_score_edit_restore_confirm_and_path_guards(client,tmp_path,monkeypatch):
    monkeypatch.setattr(service,'SCORES',tmp_path/'scores')
    pdf=vector_pdf(tmp_path/'own.pdf')
    response=client.post('/api/scores',files={'file':('../../own.pdf',pdf.read_bytes(),'application/pdf')})
    assert response.status_code==202,response.text
    sid=response.json()['id'];base=f'/api/scores/{sid}'
    for _ in range(100):
        state=client.get(base).json()
        if state['status'] in ('ready','failed'):break
        time.sleep(.02)
    assert state['status']=='ready',state
    original=client.get(base+'/score').json()['score']
    assert client.get(base+'/assets/score.musicxml').status_code==200
    patch={'revision':1,'measure':1,'hits':[{'instrument':'snare','tick':1}],'bpm':123,'reviewed':True}
    state=client.post(base+'/edit',json=patch).json();assert state['revision']==2
    assert client.post(base+'/edit',json=patch).status_code==409
    assert client.post(base+'/edit',json={'revision':2,'measure':1,'hits':[{'instrument':'../x','tick':0}]}).status_code==422
    assert client.post(base+'/restore',json={'revision':1}).status_code==200
    assert client.get(base+'/score').json()['score']==original
    confirmed=client.post(base+'/confirm',json={'revision':3}).json();assert confirmed['confirmed']
    jid=confirmed['practice_job_id'];payload=client.get(f'/api/jobs/{jid}/events.json').json()
    assert len(payload['events'])==48
    assert any(r['id']==jid and r['kind']=='PDF 악보' for r in client.get('/api/practice-scores').json())
    assert client.post(base+'/edit',json={'revision':3,'measure':1,'operation':'add'}).json()['measure_count']==5
    assert client.post(base+'/edit',json={'revision':4,'measure':1,'operation':'delete'}).json()['measure_count']==4
    assert client.get('/api/scores/not-an-id').status_code==404
    assert client.get(base+'/assets/state.json').status_code==404
    assert client.post(base+'/delete').json()['deleted']
    assert client.get(base).status_code==404 and client.get(f'/api/jobs/{jid}').status_code==404
