"""Startup and record routes with unreadable persisted rows."""
import hashlib
import logging

from fastapi.testclient import TestClient

from backend.app.jobs import service as jobs
from backend.app.main import app
from backend.app.pipeline import separate, transcribe
from backend.app.practice import log
from backend.app.scores import service as scores


def setup_records(root):
    jobs_root, scores_root, log_root = (root / part for part in ('jobs', 'scores', 'practice-log'))
    job, pdf = 'a'*32, 'b'*32
    healthy_job = jobs_root / job
    healthy_pdf = scores_root / pdf
    practice_root = healthy_job / 'practice'
    healthy_practice = 'c'*32
    (practice_root / healthy_practice).mkdir(parents=True)
    healthy_pdf.mkdir(parents=True)
    log_root.mkdir()
    jobs.write_json(healthy_job / 'state.json', dict(id=job, status='done'))
    jobs.write_json(healthy_pdf / 'state.json', dict(id=pdf, status='ready', updated_at=jobs.now(),
                                                   revision=1, backing_jobs=[job]))
    jobs.write_json(practice_root / healthy_practice / 'state.json',
                    dict(id=healthy_practice, job_id=job, status='running'))
    cases = []
    invalid = (b'{', b'', b'{"status":"queued"}',
               b'{"id":"invalid","job_id":"invalid","status":"done","bpm":NaN}')
    for i, content in enumerate(invalid, 1):
        bad_id = str(i)*32
        for directory, endpoint in (
            (jobs_root / bad_id, f'/api/jobs/{bad_id}'),
            (scores_root / bad_id, f'/api/scores/{bad_id}'),
            (practice_root / bad_id, f'/api/jobs/{job}/practice/{bad_id}'),
        ):
            directory.mkdir()
            path = directory / 'state.json'
            path.write_bytes(content)
            cases.append((path, endpoint, 'GET', hashlib.sha256(content).hexdigest()))
        path = log_root / f'{bad_id}.json'
        path.write_bytes(content)
        cases.append((path, f'/api/practice-log/{bad_id}', 'DELETE', hashlib.sha256(content).hexdigest()))
    return job, pdf, healthy_practice, cases


def test_corrupt_rows_preserved_at_startup_and_listing(tmp_path, monkeypatch, caplog):
    job, pdf, practice, cases = setup_records(tmp_path)
    monkeypatch.setattr(jobs, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(scores, 'SCORES', tmp_path / 'scores')
    monkeypatch.setattr(log, 'LOGS', tmp_path / 'practice-log')
    monkeypatch.setattr(separate, 'model', lambda: None)
    monkeypatch.setattr(transcribe, 'model', lambda: None)
    with caplog.at_level(logging.WARNING), TestClient(app, base_url='http://127.0.0.1') as client:
        assert client.get('/health').status_code == 200
        assert [row['id'] for row in client.get('/api/scores').json()] == [pdf]
        assert [row['id'] for row in client.get('/api/practice-scores').json()] == [job]
        assert client.get(f'/api/jobs/{job}/practice/{practice}').json()['status'] == 'failed'
        created = client.post('/api/practice-log', json=dict(
            screen='live', title='fixture', target_bpm=120, ok_ratio=1, mean_ms=0,
            hits=20, tempo_start=120, tempo_end=120))
        assert created.status_code == 201
        assert [row['id'] for row in client.get('/api/practice-log').json()] == [created.json()['id']]
        assert client.post(f'/api/jobs/{job}/delete').status_code == 409
        assert client.post(f'/api/scores/{pdf}/delete').status_code == 409
        for path, endpoint, method, digest in cases:
            assert 400 <= client.request(method, endpoint).status_code < 500
            assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
            assert str(path) in caplog.text
