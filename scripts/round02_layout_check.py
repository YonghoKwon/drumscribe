"""Real Chrome/CDP UI check; local profile in var/, review PNGs also in docs/."""
import base64
import hashlib
import json
import math
import socket
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import Request,urlopen
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.instruments import INSTRUMENTS
from backend.app.notation.score import write_score
import websocket

output = runtime.VAR/'qa/round02'
output.mkdir(parents=True,exist_ok=True)
profile = output/('chrome-'+uuid.uuid4().hex)
profile.mkdir()
chrome = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
server_log = (runtime.VAR/'logs/round02-browser-server.log').open('wb')
chrome_log = (runtime.VAR/'logs/round02-browser-chrome.log').open('wb')
flags = subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0
with socket.socket() as probe:
    probe.bind(('127.0.0.1', 0))
    server_port = probe.getsockname()[1]
BASE = f'http://127.0.0.1:{server_port}'
server = subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port',str(server_port),'--job-root',str(output)],cwd=runtime.ROOT,stdout=server_log,stderr=subprocess.STDOUT,creationflags=flags)
browser = None
ws = None
counter = 0
exceptions = []


def request_json(url):
    with urlopen(url,timeout=5) as response:
        return json.load(response)


def command(method,params=None):
    global counter
    counter += 1
    current = counter
    ws.send(json.dumps({'id':current,'method':method,'params':params or {}}))
    while True:
        item = json.loads(ws.recv())
        if item.get('method')=='Runtime.exceptionThrown':
            exceptions.append(item['params']['exceptionDetails'].get('text','JavaScript exception'))
        if item.get('id')==current:
            if 'error' in item:
                raise RuntimeError(str(item['error']))
            return item.get('result',{})


def evaluate(expression):
    result = command('Runtime.evaluate',{'expression':expression,'returnByValue':True,'awaitPromise':True})
    if 'exceptionDetails' in result:
        raise RuntimeError(str(result['exceptionDetails'].get('text')))
    return result.get('result',{}).get('value')


def wait_for(expression,seconds=90):
    deadline = time.monotonic()+seconds
    while time.monotonic()<deadline:
        if evaluate(expression):
            return
        error = evaluate("document.getElementById('error') && !document.getElementById('error').hidden ? document.getElementById('error').textContent : ''")
        if error:
            raise RuntimeError(error)
        time.sleep(.2)
    raise TimeoutError('UI condition not reached: '+expression)


def screenshot(name):
    metrics = command('Page.getLayoutMetrics')['cssContentSize']
    data = command('Page.captureScreenshot',{'format':'png','captureBeyondViewport':True,
           'clip':{'x':0,'y':0,'width':math.ceil(metrics['width']),'height':math.ceil(metrics['height']),'scale':1}})
    (output/name).write_bytes(base64.b64decode(data['data']))
    screens = runtime.ROOT/'docs/ai/results/screens'
    screens.mkdir(parents=True, exist_ok=True)
    (screens/('round02-'+name)).write_bytes(base64.b64decode(data['data']))


try:
    for _ in range(100):
        try:
            health=request_json(BASE+'/health'); break
        except Exception:time.sleep(.1)
    else:raise RuntimeError('layout server startup failed')
    args=[str(chrome),'--headless=new','--disable-gpu',f'--user-data-dir={profile}','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--no-first-run','--no-default-browser-check','--disable-background-networking']
    browser=subprocess.Popen(args,stdout=chrome_log,stderr=subprocess.STDOUT,creationflags=flags)
    active=profile/'DevToolsActivePort'
    for _ in range(100):
        if active.exists():break
        time.sleep(.1)
    port=active.read_text().splitlines()[0]
    with urlopen(Request(f'http://127.0.0.1:{port}/json/new?{BASE}',method='PUT'),timeout=5) as response:tab=json.load(response)
    ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=30,suppress_origin=True)
    command('Runtime.enable');command('Page.enable')
    wait_for("document.readyState==='complete' && !!window.opensheetmusicdisplay")
    proof=json.loads((runtime.ROOT/'docs/verification/round-02-browser.json').read_text())
    rows=[]
    for item in proof['uploads']:
        job_id=item['job_id']
        title=item['source_track'].split('__')[-1] if item['mode']=='drums' else 'acceptance-band'
        evaluate(f"(async()=>{{currentJob={json.dumps(job_id)};document.getElementById('sheetTitle').textContent={json.dumps(title)};document.getElementById('currentFile').textContent={json.dumps(title)};await poll(currentJob);return true}})()")
        for width,height in [(1280,1000),(375,844)]:
            command('Emulation.setDeviceMetricsOverride',{'width':width,'height':height,'deviceScaleFactor':1,'mobile':width==375})
            evaluate("window.dispatchEvent(new Event('resize'));true")
            time.sleep(1)
            counts=evaluate('systemMeasureCounts()')
            assert counts and all(c==4 for c in counts[:-1]) and 1<=counts[-1]<=4,counts
            assert evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
            rows.append({'mode':item['mode'],'width':width,'system_measure_counts':counts,'zoom':evaluate('renderer.Zoom')})
            screenshot(item['mode']+('-desktop.png' if width==1280 else '-mobile-375.png'))
        command('Emulation.setDeviceMetricsOverride',{'width':1280,'height':1000,'deviceScaleFactor':1,'mobile':False})
        evaluate("window.dispatchEvent(new Event('resize'));true");time.sleep(1)
        command('Emulation.setEmulatedMedia',{'media':'print'})
        screenshot(item['mode']+'-print.png')
        command('Emulation.setEmulatedMedia',{'media':''})
    assert not exceptions,exceptions
    (runtime.ROOT/'docs/verification/round-02-four-bar-layout.json').write_text(json.dumps({'rows':rows,'javascript_exceptions':exceptions,'reused_completed_jobs':True},indent=2)+'\n')
    print(json.dumps(rows),flush=True)

finally:
    if ws:
        try:
            command('Browser.close')
        except Exception:
            pass
        ws.close()
    if browser:
        try:
            browser.wait(timeout=10)
        except subprocess.TimeoutExpired:
            browser.terminate()
            browser.wait(timeout=10)
    server.terminate()
    server.wait(timeout=15)
    server_log.close()
    chrome_log.close()
