from backend.app.jobs import service


def test_missing_mode_defaults_to_auto_and_manual_overrides_remain(client, monkeypatch):
    monkeypatch.setattr(service, 'submit', lambda *_: None)
    for supplied, expected in (({}, 'auto'), ({'mode': 'drums'}, 'drums'), ({'mode': 'band'}, 'band')):
        response = client.post('/api/jobs', data=supplied, files={'file': ('probe.wav', b'audio')})
        assert response.status_code == 202
        job_id = response.json()['id']
        assert client.get(f'/api/jobs/{job_id}').json()['mode'] == expected
        service.release(job_id)
