import hashlib,json
from backend.app.jobs import service


def test_download_keeps_raw_attacks_outside_automatic_notation_window(client):
    job,_=service.create('drums','.wav')
    try:
        target=service.folder(job)
        raw={'duration':10.,'events':[{'onset':.2,'instrument':'kick'},
                                    {'onset':4.,'instrument':'kick'},
                                    {'onset':8.,'instrument':'snare'}]}
        service.write_json(target/'raw.json',raw)
        digest=hashlib.sha256((target/'raw.json').read_bytes()).hexdigest()
        service.update(job,status='done',duration=10.,notation_window={'start':4.,'end':6.})
        for bpm in (120.,110.):
            response=client.post(f'/api/jobs/{job}/notation',json={'bpm':bpm,'first_beat':4.})
            assert response.status_code==200
            payload=client.get(f'/api/jobs/{job}/events.json').json()
            assert payload['raw_events']==raw['events']
            assert [e['onset'] for e in payload['events']]==[4.]
            assert payload['notation']['outside_playing_passage_events']==2
            assert hashlib.sha256((target/'raw.json').read_bytes()).hexdigest()==digest
    finally:service.release(job)
