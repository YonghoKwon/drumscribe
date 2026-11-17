"""Actual isolated HTTP + headless Chrome, self-made fixtures only by default."""
import json,os
from pathlib import Path
import subprocess,sys,time
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_fixture import vector_pdf,audio_fixture
from scripts import round06_browser_smoke as browser_lib

OUT=runtime.VAR/'qa/round07/browser';BASE='http://127.0.0.1:8767'
browser_lib.OUT=OUT;browser_lib.BASE=BASE


class Headless(browser_lib.Headless):
    def wait(self,expression,seconds=120):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if self.js(expression):return
            error=self.js("['error','pdfError','liveError'].map(id=>document.getElementById(id)).filter(el=>el&&!el.hidden).map(el=>el.textContent).join(' / ')")
            if error:raise RuntimeError(error)
            time.sleep(.25)
        raise TimeoutError(expression)


def main():
    OUT.mkdir(parents=True,exist_ok=True);pdf=vector_pdf(OUT/'self-made.pdf')
    log=(OUT/'server.log').open('wb')
    server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8767','--job-root',str(OUT/'api')],
        stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original'},creationflags=subprocess.CREATE_NO_WINDOW)
    browser=None;report=dict(method='headless Chrome CDP + direct HTTP, self-made vector PDF',checks={})
    try:
        for _ in range(120):
            if server.poll() is not None:raise RuntimeError('Verification server failed to start; no process stopped')
            try:
                if httpx.get(BASE+'/health').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        report['checks']['health']=httpx.get(BASE+'/health').status_code==200
        browser=Headless();browser.command('Page.navigate',dict(url=BASE+'/scores.html'))
        browser.wait("typeof action==='function' && !actionPending")
        browser.upload('#pdfFile',pdf);browser.js("document.getElementById('pdfForm').requestSubmit();true")
        browser.wait("typeof pdfScore!=='undefined' && !!pdfScore && !!document.querySelector('#pdfNotation svg') && !actionPending",60)
        report['score_id']=sid=browser.js('pdfId');report['checks']['upload_osmd_crop']=browser.js("!document.getElementById('pdfEditor').hidden && document.getElementById('pdfCrop').width>0 && pdfScore.bars.length===4")
        browser.js("document.querySelector('#pdfGrid button[aria-label=\"킥 2번째 칸\"]').click();document.getElementById('pdfBpm').value='123';document.getElementById('pdfSave').click();true")
        browser.wait('pdfState.revision===2 && !pdfDirty && !actionPending',60)
        payload=httpx.get(BASE+f'/api/scores/{sid}/score').json()
        report['checks']['edit_save']=payload['score']['bpm']==123 and any(h['instrument']=='kick' and h['tick']==1 for h in payload['score']['bars'][0]['hits'])
        browser.js("document.getElementById('pdfUndo').click();true");browser.wait('pdfState.revision===3 && !actionPending',30)
        payload=httpx.get(BASE+f'/api/scores/{sid}/score').json()
        report['checks']['undo']=payload['score']['bpm']==120 and not any(h['instrument']=='kick' and h['tick']==1 for h in payload['score']['bars'][0]['hits'])
        browser.js("document.getElementById('pdfAdd').click();true");browser.wait('pdfState.revision===4 && !actionPending',30)
        report['checks']['add_bar']=browser.js('pdfScore.bars.length===5')
        browser.js("document.getElementById('pdfMeasure').value='1';document.getElementById('pdfMeasure').dispatchEvent(new Event('change'));true")
        browser.wait('pdfBar===1 && !actionPending');browser.js("document.getElementById('pdfRemove').click();true");browser.wait('pdfState.revision===5 && !actionPending')
        report['checks']['delete_bar']=browser.js('pdfScore.bars.length===4')
        browser.js("document.getElementById('pdfConfirm').click();true");browser.wait('pdfState.confirmed && !actionPending',30)
        jid=browser.js('pdfState.practice_job_id');report['job_id']=jid
        references=httpx.get(BASE+'/api/practice-scores').json()
        report['checks']['confirmed_practice_reference']=any(r['id']==jid and r['kind']=='PDF 악보' for r in references)
        browser.screen('pdf-desktop.png')
        browser.command('Emulation.setDeviceMetricsOverride',dict(width=390,height=844,deviceScaleFactor=1,mobile=True))
        browser.js('pdfRenderer.render();true');report['checks']['mobile_stacks']=browser.js("getComputedStyle(document.querySelector('.pdf-comparison')).gridTemplateColumns.split(' ').length===1 && document.documentElement.scrollWidth<=390")
        browser.screen('pdf-mobile.png')
        browser.command('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1000,deviceScaleFactor=1,mobile=False))
        browser.command('Page.navigate',dict(url=BASE+f'/live.html?job={jid}'))
        browser.wait("!!window.liveTest && !document.getElementById('liveControls').hidden",60)
        audio=OUT/'self-made.wav';times=audio_fixture(audio)
        browser.upload('#liveFile',audio)
        browser.js("document.getElementById('liveDetailed').checked=false;document.getElementById('livePlay').click();true")
        browser.wait('window.liveTest.running',30)
        browser.wait('window.liveTelemetry.paintEvents.length>=8',30)
        report['checks']['audio_worklet_svg_live']=browser.js("document.querySelectorAll('#liveMarks g').length>0 && Number(document.getElementById('liveBpm').textContent)>0")
        browser.screen('live-desktop.png')
        browser.wait('window.liveTelemetry.finished',30)
        telemetry=browser.js('window.liveTelemetry');latencies=[];seen=set()
        for mark in telemetry['paintEvents']:
            nearest=min(times,key=lambda t:abs(telemetry['audioStarted']+t-mark['onsetTime']))
            if abs(telemetry['audioStarted']+nearest-mark['onsetTime'])<=.050 and nearest not in seen:
                seen.add(nearest);latencies.append((mark['paintedAt']-telemetry['audioStarted']-nearest)*1000)
        import numpy as np
        report['latency']=dict(n=len(latencies),p50_ms=float(np.percentile(latencies,50)) if latencies else None,p95_ms=float(np.percentile(latencies,95)) if latencies else None,
            max_ms=max(latencies) if latencies else None,method='known WAV attack to SVG update then following requestAnimationFrame, AudioContext clock, real-speed AudioWorklet')
        report['checks']['L1']=len(latencies)>=10 and report['latency']['p95_ms']<=250
        browser.command('Emulation.setDeviceMetricsOverride',dict(width=390,height=844,deviceScaleFactor=1,mobile=True));browser.js('window.dispatchEvent(new Event("resize"));true')
        report['checks']['live_mobile']=browser.js('document.documentElement.scrollWidth<=390')
        browser.screen('live-mobile.png')
        report['telemetry']=telemetry
        report['exceptions']=browser.exceptions
        assert all(report['checks'].values()),report
        assert not browser.exceptions,browser.exceptions
    finally:
        if browser:browser.close()
        server.terminate();server.wait(timeout=30);log.close()
        (OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items() if k!='telemetry'},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
