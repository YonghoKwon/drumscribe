"""Real HTTP and headless scripts only; independent port and writable roots."""
import argparse
import bisect
import os
import subprocess
import time
import httpx
import numpy as np
from scripts.round08_common import *
from scripts.round08_pdf import BASE as PDF_BASE, PATTERNS, evaluate
from scripts.round07_live_prepare import stem
from scripts.round08_reference import union_times
from scripts.round07_fixture import vector_pdf,audio_fixture
from scripts import round06_browser_smoke as browser_lib
from scripts.round07_browser_smoke import Headless

BASE='http://127.0.0.1:8769'

def active_gpu_jobs():
    active=[]
    for path in [*(Path('C:/Project/drumscribe/var/jobs').glob('*/state.json')),
                 *(Path('C:/Project/drumscribe/var/jobs').glob('*/practice/*/state.json'))]:
        if read(path).get('status') in ('queued','running','uploading'):active.append(str(path))
    return active

class Session:
    def __enter__(self):
        self.dest=OUT/'browser';self.dest.mkdir(parents=True,exist_ok=True)
        self.log=(self.dest/'server.log').open('ab')
        self.server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8769','--job-root',str(self.dest/'api')],
            stdout=self.log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original','HF_HUB_OFFLINE':'1'},creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(200):
            if self.server.poll() is not None:raise RuntimeError('Port 8769 unavailable; no existing server stopped')
            try:
                if httpx.get(BASE+'/health').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        browser_lib.OUT=self.dest;browser_lib.BASE=BASE
        self.browser=Headless();return self
    def __exit__(self,*exc):
        try:self.browser.close()
        finally:self.server.terminate();self.server.wait(timeout=40);self.log.close()
    def upload(self,path):
        b=self.browser;b.command('Page.navigate',dict(url=BASE+'/scores.html'))
        b.wait("typeof action==='function'&&!actionPending")
        b.upload('#pdfFile',path);b.js("document.getElementById('pdfForm').requestSubmit();true")
        b.wait("!!pdfId&&!!pdfScore&&!!document.querySelector('#pdfNotation svg')&&!actionPending",120)
        return b.js('pdfId')
    def exercise(self,sid):
        b=self.browser;before=httpx.get(BASE+f'/api/scores/{sid}/score').json()['score']
        revision=b.js('pdfState.revision')
        b.js("document.querySelector('#pdfGrid button').click();document.getElementById('pdfSave').click();true")
        b.wait(f'pdfState.revision==={revision+1}&&!actionPending',60)
        b.js("document.getElementById('pdfUndo').click();true");b.wait(f'pdfState.revision==={revision+2}&&!actionPending',60)
        restored=httpx.get(BASE+f'/api/scores/{sid}/score').json()['score'];assert restored==before
        b.js("document.getElementById('pdfConfirm').click();true");b.wait('pdfState.confirmed&&!actionPending',60)
        jid=b.js('pdfState.practice_job_id')
        assert any(r['id']==jid for r in httpx.get(BASE+'/api/practice-scores').json())
        return jid,before
    def play(self,jid,source,offset=0,detailed=False):
        if detailed and active_gpu_jobs():raise RuntimeError('User GPU queue active; no overlapping inference')
        b=self.browser;b.command('Page.navigate',dict(url=BASE+f'/live.html?job={jid}'))
        b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden",120)
        b.upload('#liveFile',source)
        b.js(f"document.getElementById('liveOffset').value={offset};document.getElementById('liveStartMode').value='count';document.getElementById('liveDetailed').checked={str(detailed).lower()};document.getElementById('livePlay').click();true")
        b.wait('window.liveTest.running',30)
        b.wait('window.liveTelemetry.finished',660)
        if detailed:b.wait('!!window.liveTelemetry.precise',660)
        return b.js('({...window.liveTelemetry,notes:window.liveTest.follower.notes,resyncs:window.liveTest.follower.resyncs})')

def self_test(session):
    b=session.browser;dest=session.dest
    pdf=vector_pdf(dest/'한글 악보.pdf');sid=session.upload(pdf)
    assert b.js("document.getElementById('pdfTitle').textContent")=='한글 악보.pdf'
    assert b.js("document.getElementById('pdfQuestions').textContent.includes('확인 필요')")
    b.js("document.querySelector('[data-mapping=ride]').click();true");b.wait('pdfState.revision===2&&!actionPending',60)
    mapped=httpx.get(BASE+f'/api/scores/{sid}/score').json()
    assert all(h['instrument']=='ride' for bar in mapped['score']['bars'] for h in bar['hits'] if h.get('source_head')=='0xe0a9')
    assert '라이드' in mapped['state']['history'][-1]['action']
    b.js("document.getElementById('pdfUndo').click();true");b.wait('pdfState.revision===3&&!actionPending',60)
    jid,_=session.exercise(sid)
    # A real legacy multipart payload, not just a helper function unit test.
    boundary='round08-boundary';name='한글 악보.pdf'
    body=(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="'.encode()+name.encode('cp949')+
          b'"\r\nContent-Type: application/pdf\r\n\r\n'+pdf.read_bytes()+f'\r\n--{boundary}--\r\n'.encode())
    response=httpx.post(BASE+'/api/scores',content=body,headers={'Content-Type':f'multipart/form-data; boundary={boundary}'})
    assert response.status_code==202,response.text
    state=httpx.get(BASE+response.json()['status_url']).json();assert state['title']==name
    b.screen('pdf-desktop.png');b.command('Emulation.setDeviceMetricsOverride',dict(width=390,height=844,deviceScaleFactor=1,mobile=True))
    assert b.js('document.documentElement.scrollWidth<=390');b.screen('pdf-mobile.png')
    b.command('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1000,deviceScaleFactor=1,mobile=False))
    audio=dest/'self-made.wav';audio_fixture(audio);telemetry=session.play(jid,audio)
    assert len(telemetry['paintEvents'])>=10
    # Presentation acceptance only. L3 uses untouched audio/gold separately.
    b.js("document.getElementById('livePlay').click();true");b.wait('window.liveTest.running',30)
    b.js('window.liveTest.follower.lost=true;true');b.wait("document.getElementById('livePosition').textContent.includes('위치를 잃었어요')",5)
    b.js('window.liveTest.follower.lost=false;window.liveTest.follower.resyncs.push({time:window.liveTest.context.currentTime,tick:16});true')
    b.wait("document.getElementById('liveRecovery').textContent.includes('다시 붙었어요')",5)
    b.js('window.liveTest.finish(false);true');b.screen('live-desktop.png')
    report=dict(health=True,P4=True,utf8_browser_title=True,cp949_http_title=True,whole_score_mapping_history_restore=True,
                lost_and_resumed_presentation=True,presentation_state_injected=True,AudioWorklet=True,exceptions=b.exceptions)
    assert not b.exceptions,b.exceptions;write(OUT/'browser/self.json',report);print('self UI PASS',flush=True)

def latency(telemetry,reference,offset):
    truth=union_times(reference);values=[];seen=set();pairs=[]
    epoch=telemetry['audioStarted']
    for mark in telemetry['paintEvents']:
        actual=mark['onsetTime']-epoch+offset;i=bisect.bisect_left(truth,actual)
        choices=[j for j in (i-1,i) if 0<=j<len(truth)]
        if not choices:continue
        j=min(choices,key=lambda j:abs(truth[j]-actual))
        if abs(truth[j]-actual)>.050 or j in seen:continue
        seen.add(j);lag=(mark['paintedAt']-epoch+offset-truth[j])*1000;values.append(lag)
        pairs.append(dict(truth_time=truth[j],painted_source_time=mark['paintedAt']-epoch+offset,ms=lag))
    p95=float(np.percentile(values,95)) if values else None
    return dict(n=len(values),reference_attacks=len(truth),p50_ms=float(np.percentile(values,50)) if values else None,p95_ms=p95,
                max_ms=max(values) if values else None,L1_pass=len(values)>=10 and p95<=250,sample_rate=telemetry['sampleRate'],
                method='full real-speed separated WAV → AudioWorklet → SVG → next requestAnimationFrame; fixed acoustic reference attacks matched within ±50ms; unique attacks',
                pairs=pairs)

def levels(session,pairs,detailed=True):
    rows=[]
    for song,level in pairs:
        progress('측정',f'{song} Lv{level}: 실제 PDF 업로드·수정·복원·확정과 전체 음원 실제속도 L1 시작. 포트8769.')
        sid=session.upload(next(PDF_BASE.glob(PATTERNS[song].format(level=level))));jid,score=session.exercise(sid)
        pdf=evaluate(song,level,score);pdf['P4']=True
        ref=read(SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json')
        source=stem(song,level);offset=max(0,ref['first_downbeat_seconds'])
        telemetry=session.play(jid,source,offset,detailed=detailed and (song,level)==('cheongrok',1))
        measured=latency(telemetry,ref,offset);write(OUT/'browser'/song/f'lv{level}-latency.json',measured)
        row=dict(song=song,level=level,P4=True,score_id=sid,job_id=jid,L1={k:v for k,v in measured.items() if k!='pairs'},
                 I2=bool(telemetry.get('precise')) if (song,level)==('cheongrok',1) else None,marks=len(telemetry['paintEvents']))
        write(OUT/'browser'/song/f'lv{level}.json',row);rows.append(row)
        write(OUT/'browser/levels.json',rows)
        progress('측정',f'{song} Lv{level}: P4 PASS, L1 p95={measured["p95_ms"]}ms n={measured["n"]}; I2={row["I2"]}. 다음 곡을 계속.')
        print(song,level,'L1',measured['p95_ms'],measured['L1_pass'],'I2',row['I2'],flush=True)
    assert not session.browser.exceptions,session.browser.exceptions
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--self',action='store_true');p.add_argument('--tuning',action='store_true');a=p.parse_args()
    with Session() as session:
        if a.self:self_test(session)
        if a.tuning:write(OUT/'browser/tuning.json',levels(session,TUNING))
