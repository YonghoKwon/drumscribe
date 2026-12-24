import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from backend.app.jobs import service as jobs
from backend.app.main import app
from backend.app.pipeline import audio, transcribe
from backend.app.practice import log, service
from test_practice import done_job, perform, rock_score, wait_for_practice


METADATA = dict(mode='mic', laps=3, first_bpm=100, last_bpm=105, silent_ratio=.8)
REQUEST_ID = '89ab' * 8


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(log, 'LOGS', tmp_path / 'log')
    jobs.JOBS.mkdir()
    monkeypatch.setattr(audio, 'decode', lambda source, destination: None)
    monkeypatch.setattr(transcribe, 'transcribe', lambda _: dict(events=perform(rock_score()), duration=42))
    for pipeline in ('separate', 'transcribe'):
        module = __import__('backend.app.pipeline.' + pipeline, fromlist=['model'])
        monkeypatch.setattr(module, 'model', lambda: None)
    return TestClient(app, base_url='http://127.0.0.1')


def post(client, job, *, request_id=REQUEST_ID, metadata=METADATA, payload=b'fixture', **options):
    fields = dict(options)
    if request_id is not None:
        fields['request_id'] = request_id
    if metadata is not None:
        fields['log'] = metadata if isinstance(metadata, str) else json.dumps(metadata)
    return client.post(f'/api/jobs/{job}/practice', data=fields, files={'file': ('take.wav', payload)})


def test_idempotent_log_survives_restart_and_preserves_old_files(isolated):
    with isolated as client:
        job, _ = done_job(jobs)
        old = dict(screen='live', title='fixture', target_bpm=120, ok_ratio=.9, mean_ms=1, hits=40,
                   tempo_start=120, tempo_end=121)
        old_id = client.post('/api/practice-log', json=old).json()['id']
        old_path = log.LOGS / f'{old_id}.json'
        checksum = hashlib.sha256(old_path.read_bytes()).digest()
        first = post(client, job).json()
        assert first['id'] == REQUEST_ID
        assert post(client, job).json() == first
        state = wait_for_practice(client, first['status_url'])
        assert state['status'] == 'done'
    with isolated as client:
        assert post(client, job, revision=999).json() == first
        entry, legacy = client.get('/api/practice-log').json()
        assert (entry['kind'], entry['id'], entry['job_id'], entry['practice_id']) == (
            'practice', REQUEST_ID, job, REQUEST_ID)
        report = state['result']['report']
        for key in ('start_bar', 'end_bar', 'last_played_bar', 'target_bpm', 'played_bpm', 'ok_ratio',
                    'counts', 'excluded_measures'):
            assert entry[key] == report[key]
        assert all(entry[key] == METADATA[key] for key in METADATA)
        assert legacy['id'] == old_id
        assert hashlib.sha256(old_path.read_bytes()).digest() == checksum

        other, _ = done_job(jobs)
        second = post(client, other)
        assert second.status_code == 202 and second.json()['id'] == REQUEST_ID
        assert wait_for_practice(client, second.json()['status_url'])['status'] == 'done'
        assert {row['job_id'] for row in client.get('/api/practice-log').json() if row.get('kind') == 'practice'} == {job, other}
        assert client.delete(f'/api/practice-log/{REQUEST_ID}', params={'job_id': other}).status_code == 204
        assert client.get('/api/practice-log').json()[0]['job_id'] == job


@pytest.mark.parametrize('bad', ['../' + 'a' * 29, 'g' * 32, 'a' * 31, '', 'a' * 33])
def test_reject_bad_request_id(isolated, bad):
    with isolated as client:
        job, _ = done_job(jobs)
        assert post(client, job, request_id=bad).status_code == 422
        assert not (jobs.folder(job) / 'practice').exists()


@pytest.mark.parametrize('bad', [
    'no json', '[]', 'null', ' ' * 2048, {**METADATA, 'mode': 'listen'}, {**METADATA, 'laps': 1.5},
    {**METADATA, 'laps': 0}, {**METADATA, 'first_bpm': 19}, {**METADATA, 'last_bpm': 401},
    {**METADATA, 'silent_ratio': float('nan')}, {**METADATA, 'silent_ratio': -1}, {**METADATA, 'extra': 1},
])
def test_reject_bad_log(isolated, bad):
    with isolated as client:
        job, _ = done_job(jobs)
        assert post(client, job, metadata=bad).status_code == 422


def test_failed_upload_and_failed_analysis_are_distinct(isolated, monkeypatch):
    with isolated as client:
        job, _ = done_job(jobs)
        assert post(client, job, payload=b'').status_code == 422
        assert post(client, job).status_code == 409
        monkeypatch.setattr(transcribe, 'transcribe', lambda _: dict(events=[], duration=0))
        first = post(client, job, request_id='f' * 32).json()
        assert wait_for_practice(client, first['status_url'])['status'] == 'failed'
        assert post(client, job, request_id='f' * 32).json() == first
        assert client.get('/api/practice-log').json() == []


def test_omitted_fields_and_legacy_result_are_read_only(isolated):
    with isolated as client:
        job, _ = done_job(jobs)
        request = post(client, job, request_id=None, metadata=None).json()
        result = wait_for_practice(client, request['status_url'])['result']
        pid = request['id']
        path = service.folder(job, pid) / 'result.json'
        report = result.pop('report')
        jobs.write_json(path, result)
        saved = path.read_bytes()
        assert client.get(request['status_url']).json()['result'] == {**result, 'report': report}
        assert path.read_bytes() == saved
        assert client.get('/api/practice-log').json() == []


def test_log_write_failure_does_not_fail_result(isolated, monkeypatch):
    def unavailable(*args):
        raise OSError('test disk error')

    monkeypatch.setattr(log, 'record_practice', unavailable)
    with isolated as client:
        job, _ = done_job(jobs)
        request = post(client, job).json()
        assert wait_for_practice(client, request['status_url'])['status'] == 'done'
        assert client.get('/api/practice-log').json() == []
