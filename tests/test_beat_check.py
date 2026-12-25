"""Upload, queue, status and result of the tempo check; the analysis copy is not kept."""
import json
import time

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from backend.app import runtime
from backend.app.jobs import service as jobs
from backend.app.main import app
from backend.app.practice import beat_check, log
from scripts.round_b1_eval import SR, groove, kit
from tests.test_score_take import make, perform


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(jobs, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(jobs, 'UPLOADS', tmp_path / 'uploads')
    monkeypatch.setattr(runtime, 'VAR', tmp_path)
    monkeypatch.setattr(log, 'LOGS', tmp_path / 'practice-log')
    jobs.JOBS.mkdir()
    jobs.UPLOADS.mkdir()
    jobs.start()
    yield TestClient(app, base_url='http://127.0.0.1')
    jobs.stop()


def wav(tmp_path, audio):
    path = tmp_path / 'take.wav'
    sf.write(path, audio, SR, subtype='PCM_16')
    return path.read_bytes()


def check(client, data, **fields):
    response = client.post('/api/beat-check', files={'file': ('take.wav', data, 'audio/wav')}, data=fields)
    assert response.status_code == 202, response.text
    for _ in range(600):
        state = client.get(response.json()['status_url']).json()
        if state['status'] in ('done', 'failed'):
            return state
        time.sleep(.05)
    raise AssertionError('not finished')


def files_under(path):
    return sorted(str(p.relative_to(path)) for p in path.rglob('*') if p.is_file())


def test_result_without_a_score_and_no_analysis_copy_left(client, tmp_path):
    data = wav(tmp_path, kit(groove(np.arange(33) * .5 + .5)))
    state = check(client, data, target='120')
    assert state['status'] == 'done'
    result = state['result']
    assert result['state'] == 'ok' and result['bpm_average'] == pytest.approx(120, abs=.5)
    assert result['score'] is None and 'onsets' not in result and result['can_count'] is False
    assert files_under(beat_check.root()) == []
    assert files_under(jobs.JOBS) == [] and not (tmp_path / 'scores').exists()
    assert not jobs.PENDING


def test_leading_hats_can_be_read_either_way(client, tmp_path):
    hits = groove(np.arange(33) * .5 + 2) + [(1.0, 'hat'), (1.5, 'hat')]
    data = wav(tmp_path, kit(sorted(hits)))
    counted = check(client, data, target='120')['result']
    assert counted['count_in']['count'] == 2 and counted['can_count'] is True
    played = check(client, data, target='120', count_in='played')['result']
    assert played['count_in']['count'] == 0 and played['can_count'] is True
    assert played['start_time'] == pytest.approx(1.0, abs=.05)


def test_score_is_read_only_and_places_the_take(client, tmp_path):
    score = make(seed=3)
    score_id = 'a' * 32
    folder = jobs.JOBS / score_id
    folder.mkdir()
    (folder / 'state.json').write_text(json.dumps({'id': folder.name, 'status': 'done', 'title': '내 노래', 'revision': 2}), encoding='utf-8')
    (folder / 'events.json').write_text(json.dumps(score), encoding='utf-8')
    (folder / 'score.musicxml').write_text('<score-partwise><part/></score-partwise>', encoding='utf-8')
    before = {p: (folder / p).read_bytes() for p in files_under(folder)}
    state = check(client, wav(tmp_path, perform(score, 9, 24)), target='100', score_id=score_id)
    section = state['result']['score']
    assert (section['state'], section['first_bar'], section['last_bar'], section['title']) == ('aligned', 9, 24, '내 노래')
    assert (section['score_id'], section['score_revision'], section['bar_count']) == (score_id, 2, 24)
    assert {p: (folder / p).read_bytes() for p in files_under(folder)} == before


def test_a_given_start_bar_is_followed_only_if_the_playing_fits(client, tmp_path):
    bar = make(seed=3, meters=[16])['events']
    score = {'events': [{**e, 'grid_tick': e['grid_tick'] + 16 * i} for i in range(32) for e in bar],
             'notation': {'bpm': 100, 'bars': [{'ticks': 16, 'bpm': 100}] * 32}}
    score_id = 'b' * 32
    folder = jobs.JOBS / score_id
    folder.mkdir()
    (folder / 'state.json').write_text(json.dumps({'id': folder.name, 'status': 'done', 'title': '반복곡'}), encoding='utf-8')
    (folder / 'events.json').write_text(json.dumps(score), encoding='utf-8')
    (folder / 'score.musicxml').write_text('<score-partwise><part/></score-partwise>', encoding='utf-8')
    data = wav(tmp_path, perform(score, 9, 24))
    send = lambda **more: check(client, data, target='100', score_id=score_id, **more)['result']['score']
    # Every bar is the same, so only the player knows where this began.
    assert send()['state'] == 'unmatched'
    section = send(start_bar='9')
    assert (section['state'], section['first_bar'], section['last_bar']) == ('aligned', 9, 24)
    # A start too late to hold the take, or past the end of the score, is not believed.
    for bar_number in ('29', '40'):
        refused = send(start_bar=bar_number)
        assert refused['state'] == 'unmatched' and refused['start_bar'] == int(bar_number) and 'bars' not in refused
    response = client.post('/api/beat-check', files={'file': ('a.wav', b'x')}, data={'start_bar': '0'})
    assert response.status_code == 422


def test_bad_requests_and_failed_analysis(client, tmp_path):
    send = lambda name, data, **fields: client.post('/api/beat-check', files={'file': (name, data)}, data=fields)
    assert send('a.txt', b'x').status_code == 415
    assert send('a.wav', b'').status_code == 422
    assert send('a.wav', b'x', target='5').status_code == 422
    assert send('a.wav', b'x', beat_factor='3').status_code == 422
    assert send('a.wav', b'x', score_id='../..').status_code == 404
    assert client.get('/api/beat-check/nope').status_code == 404
    state = check(client, b'not audio at all')
    assert state['status'] == 'failed' and state['error'] == '파일 소리를 읽지 못했어요'
    assert files_under(beat_check.root()) == [] and not jobs.PENDING


def test_pending_limit_is_shared_with_the_jobs(client):
    jobs.PENDING.update('abcd')
    try:
        response = client.post('/api/beat-check', files={'file': ('a.wav', b'x')})
        assert response.status_code == 429 and response.headers['retry-after'] == '10'
    finally:
        jobs.PENDING.clear()


def test_log_keeps_old_and_new_entries(client):
    old = dict(screen='beat', title='악보 없이', target_bpm=120, ok_ratio=.9, mean_ms=1, hits=40,
               tempo_start=120, tempo_end=121)
    new = dict(screen='beat', kind='analysis', title='악보 없이', target_bpm=None, bpm_average=119.5,
               keep_ratio=.82, even_ms=9.5, even_label='고르게', trend_label='그대로', spots=[],
               report={'message': '평균 119.5 BPM.'})
    for row in (old, new, {**old, 'screen': 'live'}):
        assert client.post('/api/practice-log', json=row).status_code == 201
    rows = client.get('/api/practice-log').json()
    assert sorted(r.get('kind', '') for r in rows) == ['', '', 'analysis']
    assert client.post('/api/practice-log', json={**new, 'report': {'a': 'x' * 300_000}}).status_code == 422
    assert client.post('/api/practice-log', json={**new, 'keep_ratio': 2}).status_code == 422
    assert client.post('/api/practice-log', json={**old, 'extra': 1}).status_code == 422
