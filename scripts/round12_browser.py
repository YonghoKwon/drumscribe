"""Real isolated HTTP + headless Chrome. No Computer Use or desktop browser."""
import os,sys,time,subprocess,json,uuid
from pathlib import Path
import httpx
import numpy as np
import websocket
from scripts.round12_common import *
from scripts.round07_fixture import vector_pdf,audio_fixture
from scripts.round07_browser_smoke import Headless as PreviousHeadless
from scripts import round06_browser_smoke as browser_lib

import threading
_START_LOCK=threading.Lock()

BASE='http://127.0.0.1:8812'
class Headless(PreviousHeadless):
    def __init__(self,dest):
        with _START_LOCK:self._initialize(dest)
    def _initialize(self,dest):
        import socket
        debug_port=None
        for port in range(8820,8890):
            with socket.socket() as probe:
                try:probe.bind(('127.0.0.1',port));debug_port=port;break
                except OSError:continue
        if debug_port is None:raise RuntimeError('No free allowed Chrome debug port')
        self.counter=0;self.exceptions=[];self.profile=dest/('chrome-'+uuid.uuid4().hex);self.profile.mkdir(parents=True)
        self.log=(dest/'chrome.log').open('ab')
        self.process=subprocess.Popen(['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--user-data-dir='+str(self.profile),
            '--remote-debugging-address=127.0.0.1','--remote-debugging-port='+str(debug_port),'--no-first-run','--no-default-browser-check',
            '--disable-background-networking','--disable-sync','--autoplay-policy=no-user-gesture-required','--use-fake-device-for-media-stream',
            '--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows',
            '--use-fake-ui-for-media-stream','--window-size=1280,1000','about:blank'],stdout=self.log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        port=str(debug_port)
        try:
            for _ in range(100):
                if self.process.poll() is not None:raise RuntimeError('Headless Chrome exited before CDP was ready')
                try:
                    if httpx.get(f'http://127.0.0.1:{port}/json/version',timeout=1).status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.1)
            else:raise TimeoutError('Headless CDP startup')
        except BaseException:
            self.process.terminate();self.process.wait(timeout=20);self.log.close();raise
        try:tab=httpx.put(f'http://127.0.0.1:{port}/json/new?{BASE}/live.html',timeout=60).json()
        except BaseException:
            self.process.terminate();self.process.wait(timeout=20);self.log.close();raise
        self.ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=60,suppress_origin=True)
        self.command('Runtime.enable');self.command('Page.enable');self.wait("document.readyState==='complete'&&!!window.liveTest")
        # Windows headless Chrome occasionally leaves its first hardware
        # renderer at time=0 although state='running'. Establish a real clock
        # before any measurement; never substitute a virtual audio clock.
        self.audio_warmup=self.js("""(async()=>{const rows=[];for(let attempt=0;attempt<3;attempt++){
          const c=new AudioContext({sampleRate:44100}),o=c.createOscillator(),g=c.createGain();g.gain.value=.000001;o.connect(g).connect(c.destination);o.start();await c.resume();
          for(let i=0;i<10&&c.currentTime===0;i++)await new Promise(r=>setTimeout(r,100));
          rows.push({attempt,time:c.currentTime,state:c.state});const ok=c.currentTime>0;await c.close();if(ok)return rows;
        }throw new Error('Headless audio renderer clock did not start: '+JSON.stringify(rows));})()""")
    def wait(self,expression,seconds=120):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if self.js(expression):return
            if self.exceptions:
                write(OUT/'browser-exceptions.json',self.exceptions)
                raise RuntimeError(self.exceptions)
            err=self.js("['pdfError','liveError','beatError'].map(id=>document.getElementById(id)).filter(e=>e&&!e.hidden).map(e=>e.textContent).join(' / ')")
            if err:raise RuntimeError(err)
            time.sleep(.1)
        write(OUT/'browser-timeout.json',dict(expression=expression,state=self.js("({liveRunning:window.liveTest?.running,liveTime:window.liveTest?.context?.currentTime,liveContext:window.liveTest?.context?.state,telemetry:window.liveTelemetry,beatRunning:window.beatTest?.running,errors:['liveError','beatError'].map(id=>document.getElementById(id)?.textContent),body:document.body.innerText.slice(0,2000)})"),exceptions=self.exceptions))
        raise TimeoutError(expression)

class Session:
    def __init__(self,port=8812):
        assert 8800<=port<=8899
        self.port=port
    def __enter__(self):
        global BASE
        BASE=f'http://127.0.0.1:{self.port}'
        self.dest=OUT/'browser';self.dest.mkdir(parents=True,exist_ok=True);self.log=(self.dest/'server.log').open('ab')
        self.server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port',str(self.port),'--job-root',str(MEDIA/f'api-{self.port}')],
            stdout=self.log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','HF_HUB_OFFLINE':'1'},creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(150):
            if self.server.poll() is not None:raise RuntimeError('Port 8800 unavailable; no existing process stopped')
            try:
                if httpx.get(BASE+'/health').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        browser_lib.OUT=self.dest;browser_lib.BASE=BASE
        try:self.browser=Headless(self.dest)
        except BaseException:
            self.server.terminate();self.server.wait(timeout=30);self.log.close();raise
        return self
    def __exit__(self,*exc):
        try:self.browser.close()
        finally:self.server.terminate();self.server.wait(timeout=30);self.log.close()
    def upload_pdf(self,path):
        b=self.browser;b.command('Page.navigate',dict(url=BASE+'/scores.html'));b.wait("typeof action==='function'&&!actionPending")
        b.upload('#pdfFile',path);b.js("document.getElementById('pdfForm').requestSubmit();true");b.wait('!!pdfId&&!!pdfScore&&!actionPending')
        b.js("document.getElementById('pdfConfirm').click();true");b.wait('pdfState.confirmed&&!actionPending');return b.js('pdfState.practice_job_id')

def audio_render(b):
    return b.js("""(async()=>{
      const {BeatPlan,scheduleClick}=await import('/timing-engine.mjs');const {OnsetDetector}=await import('/live-engine.mjs');
      const rows=[];
      for(const sr of [44100,48000])for(const subdivision of [1,2,4]){
        const plan=new BeatPlan({bpm:240,startTime:1.2,leadBars:1,startBar:33,subdivision,soundBars:2,silentBars:2});
        const ctx=new OfflineAudioContext(1,sr*6,sr),events=[];
        for(let i=plan.first;plan.at(i).time<5.8;i++){const e=plan.at(i);events.push(e);if(e.audible)scheduleClick(ctx,e);}
        const rendered=await ctx.startRendering(),pcm=rendered.getChannelData(0),d=new OnsetDetector(sr),errors=[];
        for(const e of events.filter(e=>e.audible)){d.excludeClick(e.time);let found=null;for(let j=Math.floor(e.time*sr);j<Math.min(pcm.length,(e.time+.012)*sr);j++)if(Math.abs(pcm[j])>.001){found=j/sr;break;}errors.push(found===null?null:(found-e.time)*1000);}
        let hits=[];for(let j=0;j<pcm.length;j+=128)hits.push(...d.process(pcm.subarray(j,j+128)));
        rows.push({sr,subdivision,errors_ms:errors,click_only_hits:hits.length,lead:events.filter(e=>e.lead).length,first_measure:plan.at(0).measure,pattern:events.filter(e=>e.index>=0&&e.strong).map(e=>e.audible)});
      }return rows;
    })()""")

def core(session):
    b=session.browser;report=dict(checks={},screens=[]);check=report['checks']
    pdf=vector_pdf(session.dest/'한글 연습.pdf');jid=session.upload_pdf(pdf)
    audio=session.dest/'self-made.wav';audio_fixture(audio,measures=2)
    for width in (1280,390):
        b.command('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=width==390))
        b.command('Page.navigate',dict(url=BASE+f'/live.html?job={jid}'));b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden")
        b.js("document.getElementById('liveMeasure').value=2;document.getElementById('liveLead').value=2;document.getElementById('liveSubdivision').value=4;document.getElementById('liveDetailed').checked=false;document.getElementById('liveStartBpm').value=240;document.getElementById('liveMeasure').dispatchEvent(new Event('change'));true")
        b.wait("document.getElementById('livePreparation').textContent.includes('2마디부터')")
        b.upload('#liveFile',audio);b.js("document.getElementById('livePlay').click();true");b.wait('window.liveTest.running')
        b.wait("document.querySelectorAll('#liveMarks .live-current').length===2")
        check[f'live_{width}_two_bars']=b.js("document.querySelector('.live-reference').getAttribute('d')!==null&&document.querySelector('.live-performance').getAttribute('d')!==null")
        check[f'live_{width}_rests']=b.js("window.liveTest.renderer.Sheet.SourceMeasures.length===5")
        check[f'live_{width}_lead_motion']=b.js("(()=>{const a=window.liveTest.position(window.liveTest.follower.baseTick-32),b=window.liveTest.position(window.liveTest.follower.baseTick-28);return window.liveTest.renderer.GraphicSheet.MeasureList.length===5&&a.y===b.y&&b.x>a.x;})()")
        b.js("document.querySelector('#liveMarks .live-reference').scrollIntoView({block:'center',inline:'center'});true");time.sleep(.15)
        check[f'live_{width}_visible_cursors']=b.js("[...document.querySelectorAll('#liveMarks .live-current')].every(e=>{const r=e.getBoundingClientRect();return r.x>=0&&r.x<innerWidth&&r.y>=0&&r.y<innerHeight;})")
        b.screen(f'core-live-{width}.png');report['screens'].append(str(session.dest/f'core-live-{width}.png'))
        b.wait('window.liveTelemetry.finished',30)
        check[f'live_{width}_played']=b.js('window.liveTest.timing.hits.length>0')
        check[f'live_{width}_no_lead_judgment']=b.js('window.liveTest.timing.hits.every(h=>h.time>=window.liveTest.timing.startTime)')
        b.command('Page.navigate',dict(url=BASE+'/beat.html'));b.wait('!!window.beatTest')
        b.js("new Promise(resolve=>{let n=0;const timer=setInterval(()=>{document.getElementById('beatTap').click();if(++n===4){clearInterval(timer);resolve(true);}},250);})")
        check[f'tap_{width}']=b.js("Number(document.getElementById('beatBpm').value)>200&&Number(document.getElementById('beatBpm').value)<280")
        b.js("document.getElementById('beatBpm').value=120;document.getElementById('beatLead').value=0;document.getElementById('beatMode').value='local';true")
        b.upload('#beatFile',audio);b.js("document.getElementById('beatPlay').click();true");b.wait('window.beatTest.running');b.wait('window.beatTelemetry.finished',30)
        check[f'beat_{width}_results']=b.js("!document.getElementById('beatSummary').hidden&&!!document.querySelector('#beatTempo polyline')&&document.querySelectorAll('#beatPositions span').length===8&&window.beatTelemetry.summary.hits>0")
        b.screen(f'core-beat-{width}.png');report['screens'].append(str(session.dest/f'core-beat-{width}.png'))
    b.js("document.getElementById('beatMic').click();true");b.wait('window.beatTest.running',20)
    check['localhost_fake_microphone']=b.js('window.beatTest.context.state==="running"');b.js('window.beatTest.stop()')
    report['T4']=audio_render(b)
    check['T4']=all(r['click_only_hits']==0 and r['first_measure']==33 and r['lead']==4*r['subdivision'] and all(e is not None and abs(e)<=5 for e in r['errors_ms']) and r['pattern'][:4]==[True,True,False,False] for r in report['T4'])
    report['exceptions']=b.exceptions;report['pass']=all(check.values()) and not b.exceptions
    write(OUT/'core-ui.json',report);print(report,flush=True)
    return report

def extra(session):
    b=session.browser;checks={};jid=session.upload_pdf(vector_pdf(session.dest/'repeat.pdf'))
    audio=session.dest/'repeat.wav';audio_fixture(audio,measures=4)
    for width in (1280,390):
        b.command('Emulation.setDeviceMetricsOverride',dict(width=width,height=900,deviceScaleFactor=1,mobile=width==390))
        b.command('Page.navigate',dict(url=BASE+f'/live.html?job={jid}'));b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden")
        b.js("document.getElementById('liveLoop').checked=true;document.getElementById('liveEndMeasure').value=1;document.getElementById('liveLoopPercent').value=100;document.getElementById('liveLead').value=1;document.getElementById('liveSoundBars').value=1;document.getElementById('liveSilentBars').value=1;document.getElementById('liveMetronome').checked=true;document.getElementById('liveDetailed').checked=false;true")
        b.upload('#liveFile',audio);b.js("document.getElementById('livePlay').click();true");b.wait('window.liveTest.cycles.length>=1&&window.liveTest.running',30)
        checks[f'repeat_{width}']=b.js('window.liveTest.cycles[0].ok_ratio>=.9&&window.liveTest.timing.targetBpm===125&&window.liveTest.plan.leadBars===1')
        b.screen(f'extra-live-{width}.png');b.js('window.liveTest.finish(false)');b.wait('!window.liveTest.running')
        b.command('Page.navigate',dict(url=BASE+'/beat.html'));b.wait('!!window.beatTest')
        b.js("document.getElementById('beatLead').value=0;document.getElementById('beatSoundBars').value=1;document.getElementById('beatSilentBars').value=1;document.getElementById('beatClick').checked=true;true")
        b.upload('#beatFile',audio);b.js("document.getElementById('beatPlay').click();true");b.wait('window.beatTelemetry.finished',30)
        b.wait("document.querySelectorAll('#beatLog button').length>0")
        checks[f'silence_{width}']=b.js("window.beatTest.clock.hits.some(h=>window.beatTest.plan.now(h.time).silent)&&document.getElementById('beatSilentResult').textContent.includes('타격')")
        checks[f'log_{width}']=b.js("document.getElementById('beatLog').textContent.includes('회차별 맞음')&&document.getElementById('beatLog').textContent.includes('BPM')")
        before=len(httpx.get(BASE+'/api/practice-log').json());b.js("document.querySelector('#beatLog button').click();true")
        b.wait(f"document.querySelectorAll('#beatLog button').length==={before-1}")
        checks[f'delete_{width}']=len(httpx.get(BASE+'/api/practice-log').json())==before-1
        b.screen(f'extra-beat-{width}.png')
    report=dict(checks=checks,exceptions=b.exceptions,passed=all(checks.values()) and not b.exceptions)
    write(OUT/'extra-ui.json',report);print(report,flush=True)
    return report

if __name__=='__main__':
    port=int(sys.argv[sys.argv.index('--port')+1]) if '--port' in sys.argv else 8812
    with Session(port) as session:
        core(session)
        if '--extra' in sys.argv:extra(session)
