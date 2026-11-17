"""Full-file, real-speed headless attack→paint latency, both screens.

Four independent headless clients share one isolated server. No inference or
GPU jobs. Every tuning level is declared before measuring; failures retained.
"""
import sys,time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import soundfile as sf
import numpy as np
from scripts.round12_common import *
from scripts.round12_browser import Session,Headless,BASE
from scripts.round12_measure import pairs
from scripts.round12_inputs import tuning_input,TUNING_ALL
from scripts.round08_pdf import BASE as PDF_BASE,PATTERNS

def play(b,item,screen,jid=None):
    dest=MEDIA/'latency'/item['song']/f"lv{item['level']}";dest.mkdir(parents=True,exist_ok=True)
    if screen=='live':
        b.command('Page.navigate',dict(url=BASE+f'/live.html?job={jid}'));b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden")
        b.js(f"document.getElementById('liveLead').value=0;document.getElementById('liveOffset').value={item.get('offset',0)};document.getElementById('liveDetailed').checked=false;true")
        b.upload('#liveFile',Path(item['stem']));b.js("document.getElementById('livePlay').click();true");b.wait('window.liveTest.running',60)
        started=b.js('window.liveTelemetry.audioStarted');offset=item.get('offset',0)
    else:
        b.command('Page.navigate',dict(url=BASE+'/beat.html'));b.wait('!!window.beatTest');b.js("document.getElementById('beatLead').value=0;true")
        b.upload('#beatFile',Path(item['stem']));b.js("document.getElementById('beatPlay').click();true");b.wait('window.beatTest.running',60)
        started=b.js('window.beatTelemetry.startTime');offset=0
    info=sf.info(item['stem']);deadline=time.monotonic()+info.duration+45
    expression='window.liveTelemetry.finished' if screen=='live' else 'window.beatTelemetry.finished'
    while time.monotonic()<deadline:
        if b.js(expression):break
        time.sleep(1)
    else:raise TimeoutError('full-file '+screen)
    telemetry=b.js('window.liveTelemetry' if screen=='live' else 'window.beatTelemetry')
    write(dest/f'{screen}-telemetry.json',telemetry)
    offline=read(MEDIA/f"real/{item['song']}/lv{item['level']}/44100/offline.json")['times']
    truth=[started+t-offset for t in offline if t>=offset]
    groups=[]
    for event in sorted(telemetry['paintEvents'],key=lambda e:e['onsetTime']):
        if groups and event['onsetTime']-groups[-1][0]['onsetTime']<=.030:groups[-1].append(event)
        else:groups.append([event])
    # Independent simultaneous bands and chord marks share one physical
    # rhythmic onset. Use the first screen presentation for that onset.
    predicted=[sum(e['onsetTime'] for e in group)/len(group) for group in groups]
    matched=pairs(truth,predicted);latency=[(min(e['paintedAt'] for e in groups[j])-truth[i])*1000 for i,j in matched]
    row=dict(song=item['song'],level=item['level'],screen=screen,seconds=info.duration,matched=len(matched),truth=len(truth),
        recall=len(matched)/len(truth) if truth else 0,median_ms=float(np.median(latency)) if latency else None,p95_ms=float(np.percentile(latency,95)) if latency else None,
        exceptions=b.exceptions,method='full file at actual speed, 44100Hz AudioWorklet→rAF, four concurrent headless clients')
    row['pass']=row['p95_ms'] is not None and row['p95_ms']<=250 and not b.exceptions
    write(dest/f'{screen}-metrics.json',row);print(row,flush=True);return row

def tuning():
    global BASE
    BASE="http://127.0.0.1:8814"
    from scripts import round12_browser as browser_module
    with Session(8814) as session:
        jobs=[]
        for song,level in TUNING_ALL:
            item=tuning_input(song,level);jid=session.upload_pdf(Path(item['pdf']))
            jobs.extend((item,screen,jid) for screen in ('live','beat'))
        def work(job):
            b=Headless(session.dest)
            try:return play(b,*job)
            except Exception as e:return dict(song=job[0]['song'],level=job[0]['level'],screen=job[1],pass_=False,error=repr(e))
            finally:b.close()
        rows=[];last=time.monotonic()
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures=[pool.submit(work,job) for job in jobs]
            for future in as_completed(futures):
                rows.append(future.result());write(OUT/'latency-tuning.json',rows)
                print('L1 complete',len(rows),'/',len(jobs),flush=True)
                progress('L1 전체 파일',f'{len(rows)}/{len(jobs)} 전체 파일 실제 속도 측정 완료. 오류도 보존.');last=time.monotonic()

if __name__=='__main__':tuning()
