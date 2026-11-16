import hashlib
import json
import pytest
from backend.app.jobs import service
from backend.app.pipeline.beats import drum_grid


def test_unrelated_opening_is_dropped_but_sparse_song_intro_and_breaks_remain():
    # An off-tempo opening burst, followed by a sparse song intro and full groove.
    events=[dict(onset=.3+i*.073,instrument='snare') for i in range(80)]
    events += [dict(onset=12.,instrument='crash'),dict(onset=20.,instrument='kick')]
    for bar in range(20):
        for tick in range(8):
            t=36+bar*2+tick*.25
            events.append(dict(onset=t,instrument='closed_hat'))
            if tick in (0,4): events.append(dict(onset=t,instrument='kick'))
            if tick in (2,6): events.append(dict(onset=t,instrument='snare'))
        events.append(dict(onset=36+bar*2,instrument='crash'))
    original=[dict(e) for e in events]
    result=drum_grid(events,77.,120.,allow_octaves=False)
    assert result['opening_removed']
    assert result['performance_start']==12.
    assert abs(result['first_beat']-12.)<.04
    assert result['performance_end']>75.
    assert events==original


def test_manual_crop_preserves_raw_phase_and_is_reversible(client):
    job,_=service.create('drums','.wav')
    try:
        target=service.folder(job)
        raw=dict(duration=12.,events=[dict(onset=t,instrument='kick') for t in (.5,2.5,4.5,6.5,8.5,10.5)])
        service.write_json(target/'raw.json',raw)
        checksum=hashlib.sha256((target/'raw.json').read_bytes()).hexdigest()
        service.update(job,status='done',duration=12.,notation_window={'start':.5,'end':11.})
        response=client.post(f'/api/jobs/{job}/notation',json=dict(bpm=120,first_beat=.5,notation_start=6.5))
        assert response.status_code==200,response.text
        payload=client.get(f'/api/jobs/{job}/events.json').json()
        assert [e['onset'] for e in payload['events']]==[6.5,8.5,10.5]
        assert payload['notation']['first_beat']==6.5
        assert payload['events'][0]['grid_tick']==0
        assert payload['notation']['measure_count']==3
        # Omission retains the crop, restoring zero makes the original recoverable.
        service.notation(job,120.,.5)
        assert len(json.loads((target/'events.json').read_text())['events'])==3
        service.notation(job,120.,.5,0.)
        assert len(json.loads((target/'events.json').read_text())['events'])==6
        assert hashlib.sha256((target/'raw.json').read_bytes()).hexdigest()==checksum
        for start in (-.1,11.,float('inf')):
            assert client.post(f'/api/jobs/{job}/notation',json=dict(bpm=120,first_beat=.5,notation_start=start) if start!=float('inf') else dict(bpm=120,first_beat=.5,notation_start='Infinity')).status_code==422
    finally:service.release(job)
