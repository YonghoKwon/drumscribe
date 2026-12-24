def test_static_page_and_local_vendor(client):
    assert client.get('/').status_code==200
    vendor = client.get('/vendor/opensheetmusicdisplay.min.js')
    assert vendor.status_code==200 and len(vendor.content)>100000


def test_upload_validation_and_missing_jobs(client):
    assert client.get('/api/jobs/'+'0'*32).status_code==404
    assert client.get('/api/jobs/not-an-id').status_code==404
    assert client.post('/api/jobs',data={'mode':'invalid'},files={'file':('x.wav',b'audio')}).status_code==422
    assert client.post('/api/jobs',files={'file':('x.txt',b'audio')}).status_code==415
    assert client.post('/api/jobs',files={'file':('x.wav',b'')}).status_code==422


def test_request_limit_before_multipart_and_cross_origin(client):
    from backend.app.api.limits import MAX_REQUEST_BYTES
    response = client.post('/api/jobs', content=b'x', headers={'Content-Length': str(MAX_REQUEST_BYTES+1)})
    assert response.status_code == 413
    response = client.post('/api/jobs', headers={'Origin': 'https://untrusted.example'}, files={'file': ('x.wav', b'a')})
    assert response.status_code == 403
    assert client.get('/health', headers={'Host': 'attacker.example'}).status_code == 400
    assert client.get('/health').status_code == 200


def test_chunked_body_limit(client, monkeypatch):
    from backend.app.api import limits
    monkeypatch.setattr(limits, 'MAX_REQUEST_BYTES', 64)
    body = b'--boundary\r\nContent-Disposition: form-data; name="file"; filename="x.wav"\r\n\r\n' + b'a'*100 + b'\r\n--boundary--\r\n'
    response = client.post('/api/jobs', content=iter([body[:100], body[100:]]), headers={'Content-Type': 'multipart/form-data; boundary=boundary'})
    assert response.status_code == 413


def test_queue_capacity_and_release(client):
    from backend.app.jobs import service
    import pytest
    jobs = []
    try:
        for _ in range(service.MAX_PENDING):
            jobs.append(service.create('drums', '.wav')[0])
        with pytest.raises(service.QueueFull):
            service.create('drums', '.wav')
        assert client.post('/api/jobs', files={'file': ('x.wav', b'a')}).status_code == 429
        service.release(jobs.pop())
        jobs.append(service.create('drums', '.wav')[0])
    finally:
        for job_id in jobs:
            service.release(job_id)


def test_filename_cannot_control_storage(client):
    from backend.app.jobs import service
    from tests.test_e2e import wait_for_job
    response = client.post('/api/jobs', files={'file': ('../../escape.wav', b'invalid')})
    assert response.status_code == 202
    job_id = response.json()['id']
    state, _ = wait_for_job(client, job_id)
    assert state['status'] == 'failed'
    assert (service.UPLOADS/(job_id+'.wav')).exists()
    assert not (service.UPLOADS.parent/'escape.wav').exists()


def test_listen_audio_is_compact_seekable_and_scoped(client):
    from backend.app.jobs import service
    import numpy as np
    import soundfile as sf
    job_id, _ = service.create('drums', '.wav')
    try:
        assert client.get(f'/api/jobs/{job_id}/audio/original').status_code == 409
        tone = (0.2*np.sin(2*np.pi*220*np.arange(44100*2)/44100)).astype('float32')
        sf.write(service.folder(job_id)/'decoded.wav', np.stack([tone, tone], axis=1), 44100, subtype='FLOAT')
        service.update(job_id, status='done', stage='done')
        response = client.get(f'/api/jobs/{job_id}/audio/original')
        assert response.status_code == 200 and response.headers['content-type'] == 'audio/mp4'
        assert 1000 < len(response.content) < (service.folder(job_id)/'decoded.wav').stat().st_size/4
        part = client.get(f'/api/jobs/{job_id}/audio/original', headers={'Range': 'bytes=0-99'})
        assert part.status_code == 206 and len(part.content) == 100
        # No separated stem exists for a drums-only job, and names never reach the filesystem.
        assert client.get(f'/api/jobs/{job_id}/audio/drums').status_code == 404
        assert client.get(f'/api/jobs/{job_id}/audio/state.json').status_code == 404
        assert client.get('/api/jobs/'+'0'*32+'/audio/original').status_code == 404
    finally:
        service.release(job_id)


def test_tailnet_https_proxy_is_same_origin(client):
    host = 'desktop.example-tailnet.ts.net'
    assert client.get('/health', headers={'Host': host}).status_code == 200
    response = client.post('/api/jobs', headers={'Host': host, 'Origin': f'https://{host}'}, files={'file': ('x.txt', b'a')})
    assert response.status_code == 415
    response = client.post('/api/jobs', headers={'Host': host, 'Origin': 'https://other.example-tailnet.ts.net'}, files={'file': ('x.txt', b'a')})
    assert response.status_code == 403
    assert client.get('/health', headers={'Host': 'desktop.ts.net.attacker.example'}).status_code == 400


def test_delete_app_made_score_but_not_pdf_backed(client):
    import json
    from backend.app.jobs import service
    def make(job_id,**extra):
        root=service.JOBS/job_id;(root/'practice'/'p1').mkdir(parents=True)
        (root/'state.json').write_text(json.dumps(dict(id=job_id,status='done',**extra)),encoding='utf-8')
        (root/'practice'/'p1'/'state.json').write_text(
            json.dumps(dict(id='p1',job_id=job_id,status='done')),encoding='utf-8')
        return root
    made=make('a'*32)
    assert client.post(f"/api/jobs/{'a'*32}/delete").json()=={'deleted':True}
    assert not made.exists()
    pdf=make('b'*32,score_id='c'*32,source_type='pdf')
    assert client.post(f"/api/jobs/{'b'*32}/delete").status_code==409 and pdf.exists()
    busy=make('d'*32);(busy/'practice'/'p1'/'state.json').write_text(
        json.dumps(dict(id='p1',job_id='d'*32,status='running')),encoding='utf-8')
    assert client.post(f"/api/jobs/{'d'*32}/delete").status_code==409 and busy.exists()
    assert client.post(f"/api/jobs/{'e'*32}/delete").status_code==404
