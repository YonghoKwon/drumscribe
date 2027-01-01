import json
import random
import time

import pytest

from backend.app.practice.compare import compare

BPM = 100.0
BARS = 16


def rock_score(bars=BARS):
    """Rock beat with a crash on bar 1 and a tom/snare fill closing every fourth bar."""
    events = []
    for bar in range(bars):
        base = bar*16
        fill = bar % 4 == 3
        for tick in range(0, 8 if fill else 16, 2):
            events.append({'grid_tick': base+tick, 'instrument': 'closed_hat'})
        for tick in (0, 6, 8) if not fill else (0, 6):
            events.append({'grid_tick': base+tick, 'instrument': 'kick'})
        events.append({'grid_tick': base+4, 'instrument': 'snare'})
        if fill:
            for tick, instrument in zip(range(8, 16), ['snare', 'snare', 'high_tom', 'high_tom',
                                                       'mid_tom', 'mid_tom', 'floor_tom', 'floor_tom']):
                events.append({'grid_tick': base+tick, 'instrument': instrument})
        else:
            events.append({'grid_tick': base+12, 'instrument': 'snare'})
        if bar % 4 == 0:
            events.append({'grid_tick': base, 'instrument': 'crash'})
    return sorted(events, key=lambda e: e['grid_tick'])


def perform(score, ratio=1.0, lead_in=3.0, shift=lambda event: 0.0, warp=lambda tick: tick):
    sixteenth = 15.0/(BPM*ratio)
    return sorted(({'onset': lead_in+warp(e['grid_tick'])*sixteenth+shift(e), 'instrument': e['instrument'],
                    'velocity': 90} for e in score), key=lambda e: e['onset'])


@pytest.mark.parametrize('ratio', [0.9, 1.15])
def test_perfect_performance_at_another_tempo(ratio):
    score = rock_score()
    result = compare(score, BPM, perform(score, ratio))
    summary = result['summary']
    assert summary['notes'] == len(score) == summary['ok']
    assert summary['missed'] == summary['early'] == summary['late'] == summary['extra'] == 0
    assert summary['accuracy'] == 1.0
    assert result['played_bpm'] == pytest.approx(BPM*ratio, rel=0.005)
    assert result['tempo_ratio'] == pytest.approx(ratio, rel=0.005)
    assert result['offset_seconds'] == pytest.approx(3.0, abs=0.02)
    assert result['coverage'] == {'first_tick': 0, 'last_tick': BARS*16-1}
    assert abs(summary['tempo_drift_percent']) < 0.5
    assert result['tolerance_ms'] == pytest.approx(min(40, 0.18*15000/(BPM*ratio)), abs=0.2)
    assert len(result['measures']) == BARS and result['measures'][0]['index'] == 0
    assert all(m['bpm'] == pytest.approx(BPM*ratio, rel=0.005) for m in result['measures'])
    json.dumps(result, allow_nan=False)


def test_small_jitter_is_ok():
    score = rock_score()
    rng = random.Random(7)
    result = compare(score, BPM, perform(score, 0.95, shift=lambda e: rng.uniform(-0.010, 0.010)))
    assert result['summary']['ok'] == len(score)
    assert result['summary']['mean_abs_offset_ms'] < 10
    assert result['played_bpm'] == pytest.approx(95, rel=0.005)


def test_consistently_late_snare():
    score = rock_score()
    result = compare(score, BPM, perform(score, 1.0, shift=lambda e: 0.045 if e['instrument'] == 'snare' else 0.0))
    families = result['summary']['by_family']
    assert families['snare']['late'] == families['snare']['notes']
    assert families['snare']['bias_ms'] == pytest.approx(45, abs=6)
    for family in ('kick', 'hat', 'tom', 'cymbal'):
        assert families[family]['ok'] == families[family]['notes']
        assert abs(families[family]['bias_ms']) < 6
    late = [n for n in result['notes'] if n['status'] == 'late']
    assert late and all(n['family'] == 'snare' and n['offset_ms'] > 0 for n in late)


def test_dropped_notes_are_missed():
    score = rock_score()
    dropped = {id(e) for e in score if e['instrument'] == 'kick' and e['grid_tick'] % 16 == 6}
    result = compare(score, BPM, perform([e for e in score if id(e) not in dropped], 1.1))
    missed = [n for n in result['notes'] if n['status'] == 'missed']
    assert len(missed) == len(dropped) == result['summary']['missed']
    assert all(n['instrument'] == 'kick' and n['grid_tick'] % 16 == 6 and n['offset_ms'] is None and n['time'] is None
               for n in missed)
    assert result['summary']['ok'] == len(score)-len(dropped)
    assert result['measures'][0]['missed'] == 1 and result['summary']['extra'] == 0


def test_added_notes_are_extras():
    score = rock_score()
    performance = perform(score, 1.0)
    sixteenth = 15.0/BPM
    added = [{'onset': 3.0+(bar*16+10)*sixteenth, 'instrument': 'kick', 'velocity': 80} for bar in (1, 5, 9)]
    result = compare(score, BPM, performance+added)
    assert result['summary']['extra'] == 3 and result['summary']['ok'] == len(score)
    assert [e['family'] for e in result['extras']] == ['kick']*3
    assert [e['tick'] for e in result['extras']] == pytest.approx([26, 90, 154], abs=0.1)
    assert [m['extra'] for m in result['measures']][:10] == [0, 1, 0, 0, 0, 1, 0, 0, 0, 1]


def test_gradual_speed_up_is_drift_not_early_notes():
    score = rock_score()
    total = BARS*16
    # Local tempo rises linearly from 1.00x to 1.09x, so the last third of the
    # measures averages 6% faster than the first third (the reported quantity).
    gain = 0.09

    def warp(tick):
        return total/gain*__import__('math').log(1+gain*tick/total)

    result = compare(score, BPM, perform(score, 1.0, warp=warp))
    summary = result['summary']
    assert summary['tempo_drift_percent'] == pytest.approx(6, abs=2)
    assert summary['ok'] >= 0.95*len(score) and summary['missed'] == 0
    assert result['measures'][0]['bpm'] < result['measures'][7]['bpm'] < result['measures'][-1]['bpm']


def test_player_stops_halfway():
    score = rock_score()
    half = BARS*8
    result = compare(score, BPM, perform([e for e in score if e['grid_tick'] < half], 0.9))
    assert result['coverage'] == {'first_tick': 0, 'last_tick': half-1}
    for note in result['notes']:
        assert note['status'] == ('ok' if note['grid_tick'] < half else 'missed')
    assert result['measures'][-1]['bpm'] is None and result['measures'][-1]['ok'] == 0
    assert result['played_bpm'] == pytest.approx(90, rel=0.005)


def test_too_few_notes():
    score = rock_score()
    with pytest.raises(ValueError, match='Too few'):
        compare(score, BPM, perform(score[:5]))
    with pytest.raises(ValueError, match='Too few'):
        compare(score, BPM, [])
    # Unrelated hits on instruments the score never uses cannot be aligned either.
    with pytest.raises(ValueError, match='Too few'):
        compare([e for e in score if e['instrument'] == 'kick'], BPM,
                [{'onset': i*0.37, 'instrument': 'ride'} for i in range(40)])


def done_job(service):
    job_id, _ = service.create('drums', '.wav')
    service.release(job_id)
    score = rock_score()
    service.write_json(service.folder(job_id)/'events.json',
                       {'events': [{**e, 'onset': 1+e['grid_tick']*15/BPM, 'velocity': 90} for e in score],
                        'notation': {'bpm': BPM, 'first_beat': 1.0, 'lead_in_origin_tick': 0, 'measure_count': BARS}})
    service.update(job_id, status='done', stage='done', progress=100)
    return job_id, score


def wait_for_practice(client, url):
    deadline = time.monotonic()+30
    while time.monotonic() < deadline:
        response = client.get(url)
        assert response.status_code == 200
        state = response.json()
        if state['status'] in ('done', 'failed'):
            return state
        time.sleep(.05)
    pytest.fail('Practice check did not finish')


def test_practice_api(client, monkeypatch):
    from backend.app.jobs import service
    from backend.app.practice import service as practice
    from backend.app.pipeline import audio, transcribe
    job_id, score = done_job(service)
    seen = {}
    published = []
    update = practice.update

    def observe(job, run, **values):
        if values.get('status') in ('done', 'failed'):
            folder = practice.folder(job, run)
            published.append((values['status'], folder in service.PENDING,
                              sorted(p.name for p in folder.iterdir())))
        return update(job, run, **values)

    monkeypatch.setattr(practice, 'update', observe)

    def fake_decode(source, destination):
        seen['source'] = source
        assert source.exists()
        destination.write_bytes(b'wav')
        return destination

    monkeypatch.setattr(audio, 'decode', fake_decode)
    monkeypatch.setattr(transcribe, 'transcribe', lambda path: {'events': perform(score, 1.1), 'duration': 40.0})
    response = client.post(f'/api/jobs/{job_id}/practice', files={'file': ('../take.wav', b'audio')})
    assert response.status_code == 202
    body = response.json()
    assert body['status_url'] == f'/api/jobs/{job_id}/practice/{body["id"]}'
    state = wait_for_practice(client, body['status_url'])
    assert state['status'] == 'done' and state['error'] is None and state['progress'] == 100
    assert state['id'] == body['id']
    assert state['result']['summary']['ok'] == len(score)
    assert state['result']['played_bpm'] == pytest.approx(110, rel=0.005)
    target = service.folder(job_id)/'practice'/body['id']
    assert sorted(p.name for p in target.iterdir()) == ['result.json', 'state.json']
    assert seen['source'].parent == target
    assert body['id'] not in service.PENDING
    # The existing artifact route still works next to the new paths.
    assert client.get(f'/api/jobs/{job_id}/events.json').status_code == 200

    # A recording that cannot be aligned fails with a short message and leaves no audio behind.
    monkeypatch.setattr(transcribe, 'transcribe', lambda path: {'events': [], 'duration': 1.0})
    response = client.post(f'/api/jobs/{job_id}/practice', files={'file': ('take.m4a', b'audio')})
    state = wait_for_practice(client, response.json()['status_url'])
    assert state['status'] == 'failed' and 'Too few' in state['error'] and 'result' not in state
    assert sorted(p.name for p in (service.folder(job_id)/'practice'/state['id']).iterdir()) == ['state.json']
    assert published == [('done', False, ['result.json', 'state.json']), ('failed', False, ['state.json'])]


def test_locked_working_copy_keeps_the_result_until_the_next_start(client, monkeypatch):
    from pathlib import Path
    from backend.app.jobs import service
    from backend.app.pipeline import audio, transcribe
    job_id, score = done_job(service)
    monkeypatch.setattr(audio, 'decode', lambda source, destination: destination.write_bytes(b'wav'))
    monkeypatch.setattr(transcribe, 'transcribe', lambda path: {'events': perform(score, 1.1), 'duration': 40.0})
    unlink = Path.unlink

    def locked(path, missing_ok=False):
        if path.name == 'decoded.wav':
            raise PermissionError(path)
        unlink(path, missing_ok=missing_ok)

    with monkeypatch.context() as patch:
        patch.setattr(Path, 'unlink', locked)
        body = client.post(f'/api/jobs/{job_id}/practice', files={'file': ('take.wav', b'audio')}).json()
        state = wait_for_practice(client, body['status_url'])
    target = service.folder(job_id)/'practice'/body['id']
    assert state['status'] == 'done' and state['result']['summary']['ok'] == len(score)
    assert (target/'decoded.wav').exists()
    service.stop()
    service.start()
    assert sorted(p.name for p in target.iterdir()) == ['result.json', 'state.json']


def test_practice_validation(client):
    from backend.app.jobs import service
    job_id, _ = done_job(service)
    pending, _ = service.create('drums', '.wav')
    try:
        assert client.post(f'/api/jobs/{pending}/practice', files={'file': ('x.wav', b'a')}).status_code == 409
        assert client.post('/api/jobs/'+'0'*32+'/practice', files={'file': ('x.wav', b'a')}).status_code == 404
        assert client.post(f'/api/jobs/{job_id}/practice', files={'file': ('x.txt', b'a')}).status_code == 415
        assert client.post(f'/api/jobs/{job_id}/practice', files={'file': ('x.wav', b'')}).status_code == 422
        assert client.get(f'/api/jobs/{job_id}/practice/'+'0'*32).status_code == 404
        assert client.get(f'/api/jobs/{job_id}/practice/not-an-id').status_code == 404
        assert client.get(f'/api/jobs/{job_id}/practice/state.json').status_code == 404
        assert client.get('/api/jobs/'+'0'*32+'/practice/'+'0'*32).status_code == 404
        held = [service.create('drums', '.wav')[0] for _ in range(service.MAX_PENDING-1)]
        try:
            assert client.post(f'/api/jobs/{job_id}/practice', files={'file': ('x.wav', b'a')}).status_code == 429
        finally:
            for other in held:
                service.release(other)
    finally:
        service.release(pending)
