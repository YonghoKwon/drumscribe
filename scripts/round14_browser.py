"""393px real HTTP upload through registered practice reference, CPU only.

Use owned processes on 8850/8851, never user port 8000 or desktop automation.
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import Request,urlopen
import uuid
import httpx
import websocket
from scripts.round14_common import OUT,SOURCE,FILES,write,load,digest
from scripts.round07_browser_smoke import Headless
from scripts import round06_browser_smoke as browser_lib

URL='http://127.0.0.1:8850';DEST=OUT/'browser'


class Browser(Headless):
    def __init__(self):
        self.counter=0;self.exceptions=[];self.profile=DEST/('chrome-'+uuid.uuid4().hex);self.profile.mkdir(parents=True)
        self.log=(DEST/'chrome.log').open('wb')
        self.process=subprocess.Popen(['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu',
            '--user-data-dir='+str(self.profile.resolve()),'--remote-debugging-address=127.0.0.1','--remote-debugging-port=8851',
            '--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync','--disable-breakpad',
            '--window-size=393,852','about:blank'],stdout=self.log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(100):
                try:
                    with urlopen(Request('http://127.0.0.1:8851/json/new?'+URL,method='PUT')) as r:tab=json.load(r)
                    break
                except OSError:time.sleep(.1)
            else:raise RuntimeError('Owned headless browser startup failed')
            self.ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=60,suppress_origin=True)
            self.command('Runtime.enable');self.command('Page.enable')
            self.command('Emulation.setDeviceMetricsOverride',dict(width=393,height=852,deviceScaleFactor=1,mobile=True))
            self.wait("document.readyState==='complete' && !!window.opensheetmusicdisplay")
        except BaseException:
            self.process.terminate();self.process.wait(timeout=20);self.log.close();raise

    def close(self):
        try:
            self.command('Browser.close');self.ws.close();self.process.wait(timeout=20)
        finally:
            if self.process.poll() is None:self.process.terminate();self.process.wait(timeout=20)
            self.log.close()


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    for port in (8850,8851):
        with socket.socket() as s:
            assert s.connect_ex(('127.0.0.1',port))!=0,f'Occupied port {port}; preserve existing process'
    log=(DEST/'server.log').open('wb');b=None;rows=[]
    env={**os.environ,'CUDA_VISIBLE_DEVICES':'-1','HF_HUB_OFFLINE':'1','PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original'}
    server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8850','--job-root',str((DEST/'api').resolve())],
        env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    report=dict(rows=rows,exceptions=[])
    try:
        for _ in range(200):
            if server.poll() is not None:raise RuntimeError('Owned verification server failed to bind')
            try:
                if httpx.get(URL+'/health').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        browser_lib.OUT=DEST;browser_lib.BASE=URL;b=Browser()
        for key,name in FILES.items():
            row=dict(key=key,file=name)
            try:
                b.command('Page.navigate',dict(url=URL+'/scores.html'));b.wait("typeof action==='function'&&!actionPending")
                b.upload('#pdfFile',(SOURCE/name).resolve());b.js("document.getElementById('pdfForm').requestSubmit();true")
                b.wait("!!pdfId&&!!pdfScore&&!!document.querySelector('#pdfNotation svg')&&!actionPending",240)
                sid=b.js('pdfId');row['score_id']=sid
                row['comparison']=b.js("!document.getElementById('pdfEditor').hidden&&document.getElementById('pdfCrop').width>0")
                row['mobile_393']=b.js("document.documentElement.scrollWidth<=393&&getComputedStyle(document.querySelector('.pdf-comparison')).gridTemplateColumns.split(' ').length===1")
                row['korean_title']=b.js("document.getElementById('pdfTitle').textContent")==name
                score=httpx.get(URL+f'/api/scores/{sid}/score').json()['score']
                row['frozen_prediction_parity']=digest(score)==digest(load(OUT/'final'/f'{key}.score.json'))
                write(DEST/f'{key}.score.json',score)
                b.screen(f'{key}-upload-393.png')
                # Fixed seed, four written bars per file; crops stay private.
                import random
                samples=sorted(random.Random(14).sample(range(1,score['written_measure_count']+1),4))
                row['sample_written_measures']=samples
                for sample in samples:
                    index=next(i for i,bar in enumerate(score['bars']) if bar['source_measure']==sample)
                    b.js(f"document.getElementById('pdfMeasure').value='{index}';document.getElementById('pdfMeasure').dispatchEvent(new Event('change'));true")
                    b.wait(f'pdfBar==={index}&&!actionPending')
                    b.screen(f'{key}-written-{sample}-393.png')
                    box=b.js("(()=>{let r=document.querySelector('.pdf-comparison').getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height,scale:1}})()")
                    capture=b.command('Page.captureScreenshot',dict(format='png',captureBeyondViewport=True,clip=box))
                    import base64
                    (DEST/f'{key}-written-{sample}-comparison.png').write_bytes(base64.b64decode(capture['data']))
                b.js("document.getElementById('pdfConfirm').click();true");b.wait('pdfState.confirmed&&!actionPending',90)
                jid=b.js('pdfState.practice_job_id');row['job_id']=jid
                row['practice_reference']=any(r['id']==jid and r['kind']=='PDF 악보' for r in httpx.get(URL+'/api/practice-scores').json())
                b.command('Page.navigate',dict(url=URL+'/live.html?job='+jid));b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden",120)
                row['live_reference_opens']=True;b.screen(f'{key}-practice-393.png')
                row['M3']=all(row[k] for k in ('comparison','mobile_393','korean_title','practice_reference','live_reference_opens','frozen_prediction_parity'))
            except Exception as exc:row.update(M3=False,error=repr(exc))
            rows.append(row);report['exceptions']=b.exceptions;write(DEST/'results.json',report);print(row,flush=True)
    finally:
        if b:b.close()
        server.terminate();server.wait(timeout=30);log.close()
        report['ports_closed']={}
        for port in (8850,8851):
            with socket.socket() as s:report['ports_closed'][str(port)]=s.connect_ex(('127.0.0.1',port))!=0
        write(DEST/'results.json',report)


if __name__=='__main__':main()
