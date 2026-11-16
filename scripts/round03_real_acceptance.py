"""Actual HTTP auto upload for both songs; copyright data stays in var/real."""
import hashlib,json,socket,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from evaluation.real import assess,read,write
import httpx

def run():
    rows=[]
    for song in ('shutdown','cheongrok'):
        out=runtime.VAR/'real'/song
        jobs=out/'round03-api';jobs.mkdir(exist_ok=True)
        with socket.socket() as s:
            s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        assert port!=8000
        with (jobs/'server.log').open('wb') as log:
            server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port',str(port),'--job-root',str(jobs)],stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                with httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=30,trust_env=False) as client:
                    for _ in range(150):
                        try:
                            if client.get('/health').status_code==200:break
                        except httpx.ConnectError:pass
                        time.sleep(.1)
                    else:raise RuntimeError('isolated server failed to start')
                    for level in (1,2):
                        dest=out/f'lv{level}/round03-final';dest.mkdir(exist_ok=True)
                        with (out/f'lv{level}.wav').open('rb') as audio:
                            response=client.post('/api/jobs',files={'file':(f'lv{level}.wav',audio,'audio/wav')})
                        response.raise_for_status();job=response.json()['id']
                        started=time.perf_counter()
                        while time.perf_counter()-started<600:
                            state=client.get(f'/api/jobs/{job}').json()
                            if state['status'] in ('done','failed'):break
                            time.sleep(.3)
                        assert state['status']=='done',state
                        target=jobs/'jobs'/job
                        raw=read(target/'raw.json');payload=client.get(state['result']['events']).json()
                        data=dict(raw=raw,beat=state['beat_analysis'],notation=payload['notation'],state=state,port=port)
                        write(dest/'result.json',data)
                        (dest/'score.musicxml').write_bytes(client.get(state['result']['musicxml']).content)
                        before=hashlib.sha256((target/'raw.json').read_bytes()).hexdigest()
                        client.post(f'/api/jobs/{job}/notation',json=dict(bpm=state['bpm'],first_beat=state['first_beat'])).raise_for_status()
                        assert before==hashlib.sha256((target/'raw.json').read_bytes()).hexdigest()
                        reference=read(out/f'lv{level}.reference.json')
                        baseline=read(out/f'lv{level}/{"fix-final" if song=="shutdown" else "baseline"}/result.json')
                        rows.append(dict(song=song,level=level,split='tuning' if level==1 else 'confirmation',
                                         port=port,health=200,selected_mode=state['selected_mode'],raw_preserved=True,
                                         before=assess(reference,baseline['raw'],baseline['beat'],baseline['notation']),
                                         after=assess(reference,raw,data['beat'],data['notation'])))
                        write(runtime.ROOT/'docs/verification/round-03-real-final.json',rows)
                        print(song,level,'actual HTTP',port,'BPM',state['bpm'],'bars',state['measure_count'],flush=True)
            finally:
                server.terminate();server.wait(timeout=15)
    return rows

if __name__=='__main__':run()
