from backend.app.jobs import service


def test_missing_mode_defaults_to_auto_and_manual_overrides_remain(client, monkeypatch):
    monkeypatch.setattr(service, 'submit', lambda *_: None)
    for supplied, expected in (({}, 'auto'), ({'mode': 'drums'}, 'drums'), ({'mode': 'band'}, 'band')):
        response = client.post('/api/jobs', data=supplied, files={'file': ('probe.wav', b'audio')})
        assert response.status_code == 202
        job_id = response.json()['id']
        assert client.get(f'/api/jobs/{job_id}').json()['mode'] == expected
        service.release(job_id)


def test_runtime_policy_remains_readable_by_round02_server():
    import json
    from backend.app import runtime
    from backend.app.pipeline.transcribe import inference_signature
    config=json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    assert config['transcription_strategy'] in ('peak08','overlap','weak','hybrid','overlap_hybrid')
    assert inference_signature()['strategy']=='weak_onsets'
