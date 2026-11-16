"""Headless CDP acceptance against a real isolated HTTP server, no desktop UI.

Real Cheongrok Lv1 upload and practice inference; synthetic marks fixture only
tests notation rendering. All source derivatives and screenshots stay in var/.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request, urlopen
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.jobs import service
from backend.app.notation.score import write_score
from training.common import write
import websocket

OUT = runtime.VAR/'qa/round06/browser'
BASE = 'http://127.0.0.1:8766'


class Headless:
    def __init__(self):
        self.counter = 0
        self.exceptions = []
        self.profile = OUT/('chrome-'+uuid.uuid4().hex)
        self.profile.mkdir(parents=True)
        self.log = (OUT/'chrome.log').open('wb')
        self.process = subprocess.Popen([
            'C:/Program Files/Google/Chrome/Application/chrome.exe', '--headless=new',
            '--user-data-dir='+str(self.profile), '--remote-debugging-address=127.0.0.1',
            '--remote-debugging-port=0', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--disable-sync', '--disable-breakpad',
            '--autoplay-policy=no-user-gesture-required', '--window-size=1280,1000', 'about:blank'],
            stdout=self.log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
        active = self.profile/'DevToolsActivePort'
        for _ in range(100):
            if active.exists(): break
            time.sleep(.1)
        port = active.read_text().splitlines()[0]
        with urlopen(Request(f'http://127.0.0.1:{port}/json/new?{BASE}',method='PUT')) as r:
            tab = json.load(r)
        self.ws = websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=60,suppress_origin=True)
        self.command('Runtime.enable'); self.command('Page.enable')
        self.wait("document.readyState==='complete' && !!window.opensheetmusicdisplay")

    def command(self, method, params=None):
        self.counter += 1
        self.ws.send(json.dumps(dict(id=self.counter, method=method, params=params or {})))
        while True:
            item = json.loads(self.ws.recv())
            if item.get('method') == 'Runtime.exceptionThrown': self.exceptions.append(item['params'])
            if item.get('id') == self.counter:
                if 'error' in item: raise RuntimeError(item['error'])
                return item.get('result',{})

    def js(self, expression):
        r = self.command('Runtime.evaluate',dict(expression=expression,returnByValue=True,awaitPromise=True))
        if 'exceptionDetails' in r: raise RuntimeError(r['exceptionDetails'])
        return r.get('result',{}).get('value')

    def wait(self, expression, seconds=300):
        end = time.monotonic()+seconds
        while time.monotonic()<end:
            if self.js(expression): return
            error = self.js("document.getElementById('error')?.hidden===false ? document.getElementById('error').textContent : ''")
            if error: raise RuntimeError(error)
            time.sleep(.25)
        raise TimeoutError(expression)

    def upload(self, selector, source):
        root = self.command('DOM.getDocument')['root']['nodeId']
        node = self.command('DOM.querySelector',dict(nodeId=root,selector=selector))['nodeId']
        self.command('DOM.setFileInputFiles',dict(nodeId=node,files=[str(source)]))
        self.js(f"document.querySelector({json.dumps(selector)}).dispatchEvent(new Event('change',{{bubbles:true}})); true")

    def screen(self, name):
        r = self.command('Page.captureScreenshot',dict(format='png',captureBeyondViewport=False))
        (OUT/name).write_bytes(base64.b64decode(r['data']))

    def close(self):
        self.command('Browser.close'); self.ws.close()
        self.process.wait(timeout=20); self.log.close()


def http(path, headers=None):
    with urlopen(Request(BASE+path,headers=headers or {}),timeout=120) as r:
        return r.status, {k.lower():v for k,v in r.headers.items()}, r.read()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    # Fail if another server occupies our port, rather than stopping any process.
    log = (OUT/'server.log').open('wb')
    server = subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8766','--job-root',str(OUT/'api')],
        stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'DRUMSCRIBE_TRANSCRIBER':'original','PYTHONUTF8':'1'},
        creationflags=subprocess.CREATE_NO_WINDOW)
    browser = None
    report = dict(method='headless Chrome CDP + direct HTTP; no desktop automation',checks={})
    try:
        for _ in range(150):
            if server.poll() is not None: raise RuntimeError('Isolated server failed to bind')
            try:
                if http('/health')[0]==200: break
            except OSError: pass
            time.sleep(.1)
        report['checks']['health'] = http('/health')[0]==200
        browser = Headless()
        source = runtime.VAR/'real/cheongrok/lv1.wav'
        started = time.perf_counter()
        reuse = os.environ.get('ROUND06_REUSE_JOB')
        if reuse:
            browser.js(f"(async()=>{{currentJob={json.dumps(reuse)}; await poll(currentJob); return true}})()")
        else:
            browser.upload('#audioFile',source)
            browser.js("document.getElementById('uploadForm').requestSubmit(); true")
        browser.wait("document.body.dataset.view==='result' && scoreLoaded && timing && !document.getElementById('play').disabled",600)
        job = browser.js('currentJob')
        state_live = json.loads(http(f'/api/jobs/{job}')[2])
        report.update(job=job,upload_seconds=state_live['elapsed_seconds'], reused_completed_upload=bool(reuse))
        report['checks']['real_upload_to_score'] = True
        print('real upload done',job,flush=True)
        ranges = []
        for kind in ('original','drums'):
            path = f'/api/jobs/{job}/audio/{kind}'
            status,headers,body = http(path)
            for request,expected in [('bytes=0-1023',body[:1024]),('bytes=-512',body[-512:])]:
                code,h,b = http(path,{'Range':request})
                assert code==206 and b==expected and h.get('content-range','').startswith('bytes '),(code,h)
                ranges.append(dict(kind=kind,range=request,status=code,bytes=len(b)))
            assert status==200
        report['ranges'] = ranges
        report['checks']['http_range'] = True
        browser.js("document.getElementById('play').click(); true")
        browser.wait('!audio.paused && audio.currentTime>1',60)
        browser.js('seekTo(timing.start+1); true')
        browser.wait('!audio.seeking',20)
        before = browser.js('({time:audio.currentTime,position:head.style.transform,hidden:head.hidden})')
        browser.wait(f'audio.currentTime>{before["time"]+1}',20)
        after = browser.js('({time:audio.currentTime,position:head.style.transform,hidden:head.hidden})')
        browser.js('audio.pause(); seekTo(timing.start+8*timing.whole); true')
        browser.wait('!audio.seeking',20)
        sought = browser.js('({time:audio.currentTime,position:head.style.transform,hidden:head.hidden})')
        assert not before['hidden'] and not after['hidden'] and before['position']!=after['position']
        assert not sought['hidden'] and sought['position']!=before['position']
        report['playhead'] = dict(before=before,after=after,seek=sought)
        report['checks']['playback_and_playhead'] = True
        practice_reuse = os.environ.get('ROUND06_REUSE_PRACTICE')
        if practice_reuse:
            browser.js(f"(async()=>{{practice=(await jsonRequest('/api/jobs/{job}/practice/{practice_reuse}')).result; showPractice(); return true}})()")
        else:
            browser.upload('#practiceFile',source)
        browser.wait("!document.getElementById('practiceResult').hidden && !!practice",600)
        summary = browser.js('practice.summary')
        report['practice'] = summary
        assert summary['accuracy']>.5,summary
        assert browser.js("document.getElementById('practiceSummary').textContent.includes('맞게') && document.querySelectorAll('.marks .m-ok').length>0")
        report['checks']['real_practice_upload_to_result'] = True
        browser.screen('practice.png')
        raw_path = OUT/'api/jobs'/job/'raw.json'
        raw_hash = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        old_state = json.loads(http(f'/api/jobs/{job}')[2])
        crop = round(old_state['first_beat']+8*240/old_state['bpm']+.02,3)
        browser.js(f"document.getElementById('notationStart').value={crop}; document.getElementById('gridForm').requestSubmit(); true")
        browser.wait("document.getElementById('status').textContent==='박자 보정 완료'")
        payload=json.loads(http(f'/api/jobs/{job}/events.json')[2])
        assert payload['events'] and min(e['onset'] for e in payload['events'])>=crop
        assert abs(payload['notation']['first_beat']-crop)<.03
        assert abs(browser.js('timing.start')-payload['notation']['first_beat'])<.001
        assert hashlib.sha256(raw_path.read_bytes()).hexdigest()==raw_hash
        browser.command('Emulation.setDeviceMetricsOverride',dict(width=375,height=844,deviceScaleFactor=1,mobile=True))
        assert browser.js('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
        report['checks']['manual_score_start_ui_raw_preserved'] = True
        restore = dict(bpm=old_state['bpm'],first_beat=old_state['first_beat'],notation_start=old_state['notation_window']['start'])
        with urlopen(Request(BASE+f'/api/jobs/{job}/notation',data=json.dumps(restore).encode(),headers={'Content-Type':'application/json'},method='POST')) as r:
            assert r.status==200
        # Known, explicit notation marks, independent of learned mark estimation.
        service.JOBS = OUT/'api/jobs'
        fixture = 'f'*32
        target = service.folder(fixture); target.mkdir(exist_ok=True)
        events = [dict(onset=0.,instrument='snare',accent=True),dict(onset=.5,instrument='snare',flam=True),
                  dict(onset=1.,instrument='snare',ghost=True),dict(onset=1.5,instrument='snare'),
                  dict(onset=1.5,instrument='snare',subtick=1)]
        grid = write_score(events,2.,120.,0.,target/'score.musicxml')
        quantized = grid.pop('events')
        service.write_json(target/'events.json',dict(events=quantized,notation=grid))
        state = dict(id=fixture,status='done',bpm=120.,first_beat=0.,duration=2.,revision=1,measure_count=1,
                     selected_mode='drums',result=dict(musicxml=f'/api/jobs/{fixture}/score.musicxml',events=f'/api/jobs/{fixture}/events.json'))
        service.write_json(target/'state.json',state)
        browser.js(f'(async()=>{{resetPlayer(); resetPractice(); currentJob={json.dumps(fixture)}; await draw({json.dumps(state)}); document.getElementById("bpm").value=120; document.getElementById("firstBeat").value=0; document.getElementById("notationStart").value=0; return true}})()')
        browser.js('window.scrollTo(0,0); true')
        notation_checks = browser.js("""(()=>{
          const notes=renderer.GraphicSheet.MeasureList.flat(2).flatMap(m=>m.staffEntries.flatMap(e=>e.graphicalVoiceEntries.flatMap(v=>v.notes)));
          return {accent:notes.some(n=>n.sourceNote.playbackInstrumentId==='I_snare' && n.getSVGGElement()?.querySelector('.vf-modifiers path')),
                  flam:notes.some(n=>n.sourceNote.IsGraceNote && n.getSVGGElement()?.querySelector('.vf-notehead')),
                  thirty_second:notes.filter(n=>n.sourceNote.playbackInstrumentId==='I_snare' && Math.abs(n.graphicalNoteLength.RealValue-1/32)<1e-6).length===2 && document.querySelectorAll('#score .vf-beam').length>=3,
                  ghost:document.querySelectorAll('#score .ghost-parentheses').length===1};
        })()""")
        assert all(notation_checks.values()),notation_checks
        browser.command('Emulation.setDeviceMetricsOverride',dict(width=375,height=844,deviceScaleFactor=1,mobile=True))
        browser.wait("document.querySelectorAll('#score .ghost-parentheses').length===1")
        browser.js('renderFourBarSystems(); true')
        assert browser.js("document.querySelectorAll('#score .ghost-parentheses').length===1")
        browser.command('Emulation.setEmulatedMedia',dict(media='print'))
        assert browser.js("getComputedStyle(document.querySelector('#score .ghost-parentheses')).display!=='none'")
        browser.command('Emulation.setEmulatedMedia',dict(media='screen'))
        browser.command('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1000,deviceScaleFactor=1,mobile=False))
        browser.js('renderFourBarSystems(); true')
        browser.screen('marks.png')
        report['notation'] = browser.js("({paths:document.querySelectorAll('#score svg path').length,ghosts:document.querySelectorAll('#score .ghost-parentheses').length,svg:document.getElementById('score').innerHTML})")
        # Geometry and renderer output retained locally for visual inspection.
        write(OUT/'notation-render.json',report.pop('notation'))
        report['checks']['marks_render_loaded'] = True
        report['notation_checks'] = notation_checks
        report['exceptions'] = browser.exceptions
        assert not browser.exceptions
        write(runtime.ROOT/'docs/verification/round-06-browser.json',report)
        print(json.dumps(report,ensure_ascii=False),flush=True)
    finally:
        if browser: browser.close()
        server.terminate(); server.wait(timeout=20); log.close()


if __name__=='__main__': main()
