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
