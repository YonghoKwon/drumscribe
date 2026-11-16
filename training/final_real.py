"""Frozen original ROUND-03 comparison plus actual fine-tuned HTTP, var/real only."""
import hashlib
import os
import socket
import subprocess
import sys
import time
from training.common import ROOT, read, write, assert_idle


def main():
    import httpx
    from evaluation.real import assess
    rows=[]
    for song in ('shutdown','cheongrok'):
        out=ROOT/'var/real'/song
        jobs=out/'round04-api';jobs.mkdir(exist_ok=True)
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        if port==8000:raise RuntimeError('Refusing user port8000')
        with (jobs/'server.log').open('ab') as log:
            server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port',str(port),'--job-root',str(jobs)],
                 stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'DRUMSCRIBE_TRANSCRIBER':'finetuned'},creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                with httpx.Client(base_url=f'http://127.0.0.1:{port}',timeout=30,trust_env=False) as client:
                    for _ in range(300):
                        try:
                            if client.get('/health').status_code==200:break
                        except httpx.ConnectError:pass
                        time.sleep(.1)
                    else:raise RuntimeError('Isolated final server did not start')
                    for level in (1,2):
                        assert_idle();dest=out/f'lv{level}/round04-final';dest.mkdir(exist_ok=True)
                        baseline=read(out/f'lv{level}/round03-final/result.json')
                        reference=read(out/f'lv{level}.reference.json')
                        path=dest/'result.json'
                        if path.exists():
                            data=read(path)
                        else:
                            with (out/f'lv{level}.wav').open('rb') as audio:
                                response=client.post('/api/jobs',files={'file':(f'lv{level}.wav',audio,'audio/wav')})
                            response.raise_for_status();job=response.json()['id']
                            start=time.perf_counter()
                            while time.perf_counter()-start<1200:
                                state=client.get(f'/api/jobs/{job}').json()
                                if state['status'] in ('done','failed'):break
                                time.sleep(.5)
                            if state['status']!='done':raise RuntimeError(state)
                            folder=jobs/'jobs'/job;raw=read(folder/'raw.json')
                            payload=client.get(state['result']['events']).json()
                            data=dict(raw=raw,beat=state['beat_analysis'],notation=payload['notation'],state=state,port=port)
                            (dest/'score.musicxml').write_bytes(client.get(state['result']['musicxml']).content)
                            before=hashlib.sha256((folder/'raw.json').read_bytes()).hexdigest()
                            client.post(f'/api/jobs/{job}/notation',json=dict(bpm=state['bpm'],first_beat=state['first_beat'])).raise_for_status()
                            if before!=hashlib.sha256((folder/'raw.json').read_bytes()).hexdigest():raise RuntimeError('Notation correction changed raw transcription')
                            data['raw_preserved']=True;write(path,data)
                        expected=read(ROOT/'training/selection.json')['weights_sha256']
                        if data['raw']['inference'].get('finetune_weights_sha256')!=expected:raise RuntimeError('Real evaluation used another model')
                        rows.append(dict(song=song,level=level,health=200,port=data['port'],raw_preserved=data['raw_preserved'],
                            before=assess(reference,baseline['raw'],baseline['beat'],baseline['notation']),
                            after=assess(reference,data['raw'],data['beat'],data['notation'])))
                        write(ROOT/'docs/verification/round-04-real.json',rows)
                        print('Final frozen real',song,level,rows[-1]['after']['all_micro'],flush=True)
            finally:
                server.terminate();server.wait(timeout=15)
    print('Completed frozen real4/4',flush=True)


if __name__=='__main__':main()
