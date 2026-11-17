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
