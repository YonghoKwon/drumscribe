"""Durable log, untrusted identifiers, and actual shared browser engine."""
import subprocess
from pathlib import Path
from fastapi.testclient import TestClient
from fastapi import FastAPI
from backend.app.practice import log

def test_log_persists_filters_invalid_and_deletes(monkeypatch,tmp_path):
    monkeypatch.setattr(log,'LOGS',tmp_path/'logs')
    app=FastAPI();app.include_router(log.router)
    with TestClient(app) as client:
        value=dict(screen='beat',title='한글 연습',target_bpm=120,ok_ratio=.95,mean_ms=-3,hits=20,tempo_start=120,tempo_end=121)
        r=client.post('/api/practice-log',json=value);assert r.status_code==201
        row=r.json();assert (log.LOGS/(row['id']+'.json')).is_file()
        assert client.get('/api/practice-log').json()[0]['title']=='한글 연습'
        assert client.post('/api/practice-log',json={**value,'ok_ratio':1.1}).status_code==422
        assert client.post('/api/practice-log',json={**value,'start_bar':3,'end_bar':2}).status_code==422
        assert client.delete('/api/practice-log/not-an-id').status_code==404
        assert client.delete('/api/practice-log/'+row['id']).status_code==204
        assert client.get('/api/practice-log').json()==[]

def test_timing_engine():
    root=Path(__file__).resolve().parents[1]
    result=subprocess.run(['node','tests/timing_engine_test.mjs'],cwd=root,capture_output=True,text=True)
    assert result.returncode==0,result.stdout+result.stderr

def test_separate_x_passages_can_be_corrected_once():
    from backend.app.scores.importer import _score_mapping,answer_mapping
    def hit(step):return dict(source_head='0xe0a9',source_step=step,instrument='closed_hat')
    bars=[dict(text='',hits=[hit(-1)]),dict(text='',hits=[hit(0)])]
    mapping,questions=_score_mapping(bars)
    assert mapping['x_top']=='ride' and len(questions)==1
    score=dict(bars=bars,questions=questions);answer_mapping(score,'x_top','closed_hat')
    assert all(h['instrument']=='closed_hat' for b in bars for h in b['hits'])

def test_quarter_tuplet_is_not_beamed(tmp_path):
    from backend.app.scores.notation import write_score
    import xml.etree.ElementTree as ET
    score=dict(bpm=120,bars=[dict(time_signature='4/4',hits=[dict(instrument='closed_hat',tick=0),dict(instrument='closed_hat',tick=8/3)])])
    path=tmp_path/'self-authored.musicxml';write_score(score,path);tree=ET.parse(path)
    assert any(n.findtext('type')=='quarter' and n.find('time-modification') is not None for n in tree.findall('.//note'))
    assert all(n.findtext('type') in ('eighth','16th','32nd') for n in tree.findall('.//note') if n.find('beam') is not None)
