"""Actual isolated server and headless Chrome, using only ports 8900/8901."""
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
from scripts.round11_probe import BASE as PDF_BASE,OUT,write
from scripts.round11_fixture import outline_pdf
from scripts.round07_browser_smoke import Headless
from scripts import round06_browser_smoke as browser_lib

URL='http://127.0.0.1:8900'
DEST=OUT/'browser'

class Browser(Headless):
    def __init__(self):
        self.counter=0;self.exceptions=[];self.profile=DEST/('chrome-'+uuid.uuid4().hex);self.profile.mkdir(parents=True)
        self.log=(DEST/'chrome.log').open('wb')
        self.process=subprocess.Popen(['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu',
            '--user-data-dir='+str(self.profile.resolve()),'--remote-debugging-address=127.0.0.1','--remote-debugging-port=8901',
            '--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync','--disable-breakpad',
            '--window-size=1280,1000','about:blank'],stdout=self.log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(100):
            try:
                with urlopen(Request('http://127.0.0.1:8901/json/new?'+URL,method='PUT')) as r:tab=json.load(r)
                break
            except OSError:time.sleep(.1)
        else:raise RuntimeError('Task headless Chrome failed to start')
        self.ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=60,suppress_origin=True)
        self.command('Runtime.enable');self.command('Page.enable')
        self.wait("document.readyState==='complete' && !!window.opensheetmusicdisplay")

def main():
    DEST.mkdir(parents=True,exist_ok=True)
    for port in (8900,8901):
        with socket.socket() as s:
            if s.connect_ex(('127.0.0.1',port))==0:raise RuntimeError(f'Port {port} occupied; existing process preserved')
    log=(DEST/'server.log').open('wb');b=None;rows=[]
    env={**os.environ,'CUDA_VISIBLE_DEVICES':'-1','HF_HUB_OFFLINE':'1','PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original'}
    server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8900','--job-root',str((DEST/'api').resolve())],env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(200):
            if server.poll() is not None:raise RuntimeError('Verification server failed to bind; existing servers preserved')
            try:
                if httpx.get(URL+'/health').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        browser_lib.OUT=DEST;browser_lib.BASE=URL;b=Browser()
        paths=[outline_pdf(DEST/'직접 만든 윤곽선.pdf',printer=True),*sorted(PDF_BASE.glob('*너를*pdf'))]
        for i,path in enumerate(paths):
            row=dict(file=path.name)
            try:
                b.command('Page.navigate',dict(url=URL+'/scores.html'));b.wait("typeof action==='function'&&!actionPending")
                b.upload('#pdfFile',path.resolve());b.js("document.getElementById('pdfForm').requestSubmit();true")
                b.wait("!!pdfId&&!!pdfScore&&!!document.querySelector('#pdfNotation svg')&&!actionPending",240)
                sid=b.js('pdfId');row['score_id']=sid
                row['comparison']=b.js("!document.getElementById('pdfEditor').hidden&&document.getElementById('pdfCrop').width>0")
                b.screen(f'{i}-desktop.png')
                b.command('Emulation.setDeviceMetricsOverride',dict(width=393,height=852,deviceScaleFactor=1,mobile=True))
                b.js('pdfRenderer.render();true')
                row['mobile_393']=b.js("document.documentElement.scrollWidth<=393&&getComputedStyle(document.querySelector('.pdf-comparison')).gridTemplateColumns.split(' ').length===1")
                b.screen(f'{i}-mobile-393.png')
                row['korean_title']=b.js("document.getElementById('pdfTitle').textContent")==path.name
                if i:
                    from scripts.round11_excerpts import comparisons
                    payload=httpx.get(URL+f'/api/scores/{sid}/score').json()['score']
                    row['samples']=comparisons(b,payload,i)
                b.js("document.getElementById('pdfConfirm').click();true");b.wait('pdfState.confirmed&&!actionPending',90)
                jid=b.js('pdfState.practice_job_id');row['job_id']=jid
                row['practice_reference']=any(r['id']==jid and r['kind']=='PDF 악보' for r in httpx.get(URL+'/api/practice-scores').json())
                b.command('Page.navigate',dict(url=URL+'/live.html?job='+jid));b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden",120)
                row['live_reference_opens']=True
                row['O3']=all(row[k] for k in ('comparison','mobile_393','korean_title','practice_reference','live_reference_opens'))
            except Exception as exc:row.update(O3=False,error=repr(exc))
            finally:b.command('Emulation.setDeviceMetricsOverride',dict(width=1280,height=1000,deviceScaleFactor=1,mobile=False))
            rows.append(row);write(DEST/'results.json',dict(rows=rows,exceptions=b.exceptions));print(row,flush=True)
    finally:
        if b:b.close()
        server.terminate();server.wait(timeout=30);log.close()

if __name__=='__main__':main()
