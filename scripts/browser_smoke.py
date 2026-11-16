"""Real Chrome/CDP UI check; Python only, with browser profile and outputs in var/."""
import base64
import hashlib
import json
import math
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

output = runtime.VAR/'qa'
output.mkdir(parents=True,exist_ok=True)
profile = output/('chrome-'+uuid.uuid4().hex)
profile.mkdir()
chrome = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
server_log = (runtime.VAR/'logs/browser-server.log').open('wb')
chrome_log = (runtime.VAR/'logs/browser-chrome.log').open('wb')
flags = subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0
server = subprocess.Popen([sys.executable,'-m','backend.app','--port','8765'],cwd=runtime.ROOT,stdout=server_log,stderr=subprocess.STDOUT,creationflags=flags)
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


try:
    for _ in range(100):
        try:
            health = request_json('http://127.0.0.1:8765/health')
            break
        except Exception:
            time.sleep(.1)
    else:
        raise RuntimeError('UI test server did not start')
    # An actual curl request, separately from in-process API tests.
    curl = subprocess.run(['curl.exe','-sS','-o',str(output/'health.json'),'-w','%{http_code}','http://127.0.0.1:8765/health'],capture_output=True,text=True,check=True)
    assert curl.stdout=='200',curl.stdout
    args = [str(chrome),'--headless=new',f'--user-data-dir={profile}','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0',
            '--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-default-apps','--disable-sync',
            '--disable-breakpad','--disable-crash-reporter','--window-size=1280,1000','about:blank']
    browser = subprocess.Popen(args,stdout=chrome_log,stderr=subprocess.STDOUT,creationflags=flags)
    active = profile/'DevToolsActivePort'
    for _ in range(100):
        if active.exists():
            break
        time.sleep(.1)
    port = active.read_text().splitlines()[0]
    with urlopen(Request(f'http://127.0.0.1:{port}/json/new?http://127.0.0.1:8765',method='PUT'),timeout=5) as response:
        tab = json.load(response)
    ws = websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=30,suppress_origin=True)
    command('Runtime.enable')
    command('Page.enable')
    command('Emulation.setDeviceMetricsOverride',{'width':1280,'height':1000,'deviceScaleFactor':1,'mobile':False})
    wait_for("document.readyState==='complete' && !!window.opensheetmusicdisplay")
    dom = command('DOM.getDocument')
    node = command('DOM.querySelector',{'nodeId':dom['root']['nodeId'],'selector':'#audioFile'})['nodeId']
    source = runtime.VAR/'tmp/smoke-10s.wav'
    if not source.exists():
        import soundfile as sf
        manifest = json.loads((runtime.ROOT/'evaluation/datasets/drums_only.json').read_text(encoding='utf-8'))
        item = next(x for x in manifest['tracks'] if x['duration_metadata']>=10)
        samples,rate = sf.read(runtime.ROOT/item['audio'],dtype='float32',always_2d=True)
        sf.write(source,samples[:rate*10].mean(axis=1),rate)
    command('DOM.setFileInputFiles',{'nodeId':node,'files':[str(source)]})
    evaluate("document.getElementById('audioFile').dispatchEvent(new Event('change',{bubbles:true})); document.getElementById('uploadForm').requestSubmit(); true")
    wait_for("document.getElementById('progress').value===100 && !!document.querySelector('#score svg')")
    job_id = evaluate('currentJob')
    raw = runtime.VAR/'jobs'/job_id/'raw.json'
    before = hashlib.sha256(raw.read_bytes()).hexdigest()
    live_svg = evaluate("document.querySelectorAll('#score svg').length")
    screenshot('live-score-desktop.png')
    evaluate("document.getElementById('bpm').value=98; document.getElementById('firstBeat').value=.25; document.getElementById('gridForm').requestSubmit(); true")
    wait_for("document.getElementById('status').textContent.includes('박자 보정 완료')")
    assert hashlib.sha256(raw.read_bytes()).hexdigest()==before
    # Check all glyphs with a declared synthetic notation fixture, separate from real API acceptance.
    events = [{'onset':i*.5,'instrument':name,'velocity':100} for i,name in enumerate(INSTRUMENTS)]
    fixture = output/'all-instruments.musicxml'
    write_score(events,7.5,120,0,fixture)
    xml = json.dumps(fixture.read_text(encoding='utf-8'))
    evaluate(f"(async()=>{{await renderer.load({xml});renderer.render();return true}})()")
    screenshot('all-instruments-desktop.png')
    # Test print wiring without opening a native printer dialog, then actual print CSS.
    evaluate("window.print=()=>{window.__printCalled=true}; document.getElementById('print').click(); true")
    assert evaluate('window.__printCalled===true')
    command('Emulation.setEmulatedMedia',{'media':'print'})
    assert evaluate("[...document.querySelectorAll('.no-print')].every(x=>getComputedStyle(x).display==='none')")
    screenshot('print-css.png')
    command('Emulation.setEmulatedMedia',{'media':''})
    command('Emulation.setDeviceMetricsOverride',{'width':390,'height':844,'deviceScaleFactor':1,'mobile':True})
    evaluate("window.dispatchEvent(new Event('resize')); true")
    time.sleep(.5)
    assert evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
    screenshot('mobile-390.png')
    pan = evaluate("(()=>{const x=document.querySelector('.score-scroll'); x.scrollLeft=x.scrollWidth; return x.scrollLeft>0})()")
    assert pan
    screenshot('mobile-scroll-right.png')
    assert not exceptions,exceptions
    report = {'health_http':int(curl.stdout),'browser':command('Browser.getVersion'),
              'real_wav_upload':True,'job_id':job_id,'live_score_svg_pages':live_svg,
              'rescore_bpm':98,'rescore_raw_sha256_unchanged':True,'score_horizontal_scroll_works':pan,
              'synthetic_instrument_fixture':len(INSTRUMENTS),'mobile_viewport':390,'body_horizontal_overflow':False,
              'print_button_wiring':True,'print_css':True,'physical_printer':'not tested',
              'ios_safari':'not tested','javascript_exceptions':exceptions,
              'screenshots':['var/qa/'+x for x in ('live-score-desktop.png','all-instruments-desktop.png','print-css.png','mobile-390.png')]}
    (output/'browser-proof.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)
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
