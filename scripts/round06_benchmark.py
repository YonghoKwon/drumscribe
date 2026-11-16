"""Fresh four-minute sequential real_songs pipeline, with unchanged-output check."""
import os
import subprocess
import sys
import time
from training.common import ROOT,read,write,assert_idle
from scripts.round06_verify import OUT,REPORT


def user_pid():
    return subprocess.check_output(['powershell.exe','-NoProfile','-Command',
        '(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip()


def main():
    import httpx
    assert_idle()
    dest=ROOT/'var/qa/round06/benchmark';dest.mkdir(parents=True,exist_ok=True)
    clip=OUT/'gaehwa/round05-benchmark/four-minutes.wav'
    assert clip.is_file()
    previous=read(REPORT/'round-05-time-health.json')
    oldraw=OUT/'gaehwa/round05-benchmark/api/jobs'/previous['job']/'raw.json'
    before=user_pid()
    with (dest/'server.log').open('wb') as log:
        process=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8766','--job-root',str(dest/'api')],
            stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1','DRUMSCRIBE_TRANSCRIBER':'real_songs'},
            creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with httpx.Client(base_url='http://127.0.0.1:8766',trust_env=False,timeout=120) as client:
                for _ in range(300):
                    if process.poll() is not None:raise RuntimeError('Verification port unavailable')
                    try:
                        if client.get('/health').status_code==200:break
                    except httpx.ConnectError:pass
                    time.sleep(.1)
                else:raise RuntimeError('Verification server health timeout')
                start=time.perf_counter()
                with clip.open('rb') as f:r=client.post('/api/jobs',files={'file':('four-minutes.wav',f,'audio/wav')},data={'mode':'band'})
                r.raise_for_status();job=r.json()['id'];stages=[];warned=False
                while time.perf_counter()-start<900:
                    state=client.get(f'/api/jobs/{job}').json()
                    if not stages or stages[-1]['stage']!=state['stage']:
                        stages.append(dict(stage=state['stage'],elapsed=time.perf_counter()-start))
                        print(stages[-1],flush=True)
                    if state['status'] in ('done','failed'):break
                    if time.perf_counter()-start>120 and not warned:
                        print('IMMEDIATE: four-minute processing exceeds 120 seconds',flush=True);warned=True
                    time.sleep(.25)
                assert state['status']=='done',state
                elapsed=time.perf_counter()-start
                raw=read(dest/'api/jobs'/job/'raw.json')
                exact=raw['events']==read(oldraw)['events']
                result=dict(duration=240,wall_seconds=elapsed,pipeline_seconds=state['elapsed_seconds'],
                    previous_round05_seconds=previous['wall_seconds'],difference_seconds=elapsed-previous['wall_seconds'],
                    stage_timings=raw['stage_timings'],transcription_seconds=raw['elapsed_seconds'],
                    observed_stages=stages,raw_events_identical_to_round05=exact,raw_event_count=len(raw['events']),
                    port=8766,user8000_before=before,user8000_after=user_pid(),job=job,
                    optimization_adopted=False,notes='Timing instrumentation only. Sequential two-model decoding retained; no reduced precision, batch changes, skipped passes, or configuration selection. Single timing comparison is not proof of a speedup.')
                write(REPORT/'round-06-time.json',result)
                assert before==result['user8000_after']
                assert exact,'Timing-only change altered frozen raw predictions'
                print(result,flush=True)
        finally:
            process.terminate();process.wait(timeout=20)


if __name__=='__main__':main()
