"""Real ffmpeg, real CUDA/CPU models and actual multipart uploads. No model mocks."""
import hashlib
import json
import subprocess
import time
import xml.etree.ElementTree as ET
import pytest
from backend.app import runtime
from backend.app.jobs import service
from backend.app.notation.score import measure_errors
from required_assets import require_asset


def wait_for_job(client, job_id):
    deadline = time.monotonic()+240
    stages = []
    while time.monotonic()<deadline:
        response = client.get(f'/api/jobs/{job_id}')
        assert response.status_code==200
        state = response.json()
        if not stages or stages[-1] != state['stage']:
            stages.append(state['stage'])
        if state['status'] in ('done','failed'):
            return state,stages
        time.sleep(.1)
    pytest.fail('Real-model API job did not finish within 240 seconds')


@pytest.mark.parametrize('set_name,mode', [('drums_only','drums'),('band_mix','band'),('band_mix','auto'),('drums_only','auto')])
def test_real_upload_to_musicxml_and_rescore_without_retranscription(client,tmp_path,set_name,mode):
    manifest = json.loads((runtime.ROOT/f'evaluation/datasets/{set_name}.json').read_text(encoding='utf-8'))
    item = next(x for x in manifest['tracks'] if x.get('duration_metadata',x.get('duration',0))>=10)
    source = runtime.ROOT/item['audio']
    require_asset(source)
    from backend.app.pipeline.checkpoints import effective_config
    config = json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    checkpoint = runtime.ROOT / effective_config(config)[1]['path']
    for name in ('model.safetensors', 'config.json', 'adt_config.yaml'):
        require_asset(checkpoint / name)
    require_asset(runtime.VAR / 'models/adt-str-source/adt_transcriber.py')
    if mode=='band':
        encoded = tmp_path/'band.mp3'
        subprocess.run([str(runtime.BIN/'ffmpeg.exe'),'-nostdin','-loglevel','error','-y','-i',str(source),'-c:a','libmp3lame','-b:a','192k',str(encoded)],check=True)
        source = encoded
    with source.open('rb') as audio:
        response = client.post('/api/jobs',data={'mode':mode},files={'file':(source.name,audio,'audio/mpeg' if mode=='band' else 'audio/wav')})
    assert response.status_code==202,response.text
    job_id = response.json()['id']
    state,stages = wait_for_job(client,job_id)
    assert state['status']=='done',state
    if mode == 'auto':
        assert state['selected_mode'] == 'band'
        assert state['mode_decision']['policy'] == 'always_separate'
        assert 'separating' in stages
        if set_name=='drums_only':
            assert state['mode_decision']['diagnostic_mode']=='drums'
    elif mode=='drums':
        assert state['selected_mode']=='drums'
        assert 'separating' not in stages
    assert state['progress']==100
    raw_path = service.folder(job_id)/'raw.json'
    raw_hash = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    result = client.get(state['result']['musicxml'])
    assert result.status_code==200
    assert ET.fromstring(result.content).tag=='score-partwise'
    assert not measure_errors(service.folder(job_id)/'score.musicxml')
    payload = client.get(state['result']['events']).json()
    assert payload['raw_events']==json.loads(raw_path.read_text(encoding='utf-8'))['events']
    old_events = payload['events']
    corrected = client.post(f'/api/jobs/{job_id}/notation',json={'bpm':111.0,'first_beat':.2})
    assert corrected.status_code==200,corrected.text
    assert corrected.json()['revision']==state['revision']+1
    assert hashlib.sha256(raw_path.read_bytes()).hexdigest()==raw_hash
    new_events = client.get(state['result']['events']).json()['events']
    assert [{k:v for k,v in x.items() if k!='grid_tick'} for x in old_events] == [{k:v for k,v in x.items() if k!='grid_tick'} for x in new_events]
    assert not measure_errors(service.folder(job_id)/'score.musicxml')
    assert client.post(f'/api/jobs/{job_id}/notation',json={'bpm':401,'first_beat':0}).status_code==422
    assert client.post(f'/api/jobs/{job_id}/notation',json={'bpm':120,'first_beat':state['duration']+1}).status_code==422
    proof_path = runtime.VAR/'e2e-proof.json'
    proof = json.loads(proof_path.read_text(encoding='utf-8')) if proof_path.exists() else {}
    proof['auto_drums' if mode=='auto' and set_name=='drums_only' else mode] = {'source_track':item['id'],'job_id':job_id,'input_format':source.suffix,
                   'device':json.loads(raw_path.read_text(encoding='utf-8'))['device'],
                   'elapsed_seconds':state['elapsed_seconds'],'stages_observed':stages,
                   'notes':len(old_events),'measures':state['measure_count'],'status':'PASS',
                   'rescore_raw_hash_unchanged':True,'rescore_revision':corrected.json()['revision']}
    proof_path.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')


def test_decode_failure_is_reported_and_server_survives(client):
    response = client.post('/api/jobs',data={'mode':'drums'},files={'file':('broken.wav',b'not audio','audio/wav')})
    assert response.status_code==202
    state,_ = wait_for_job(client,response.json()['id'])
    assert state['status']=='failed'
    assert 'decode failed' in state['error'].lower()
    assert client.get('/health').status_code==200


def test_long_audio_rejected_before_model_and_concurrent_failures(client, tmp_path):
    import numpy as np
    import soundfile as sf
    from backend.app.pipeline.audio import MAX_DURATION
    long_audio = tmp_path/'long.flac'
    sf.write(long_audio, np.zeros((MAX_DURATION+1)*8000, dtype='float32'), 8000)
    with long_audio.open('rb') as audio:
        first = client.post('/api/jobs', files={'file': ('long.flac', audio)})
    second = client.post('/api/jobs', files={'file': ('broken.wav', b'invalid')})
    assert first.status_code == second.status_code == 202
    ids = [response.json()['id'] for response in (first, second)]
    assert len(set(ids)) == 2
    states = [wait_for_job(client, job_id)[0] for job_id in ids]
    assert all(state['status'] == 'failed' for state in states)
    assert '600 seconds' in states[0]['error']
    assert 'decode failed' in states[1]['error'].lower()
    assert all(not (service.folder(job_id)/'raw.json').exists() for job_id in ids)
    assert not service.PENDING
