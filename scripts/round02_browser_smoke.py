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

output = runtime.VAR/'qa/round02-fix'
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
    (screens/('round02-fix-'+name)).write_bytes(base64.b64decode(data['data']))


try:
    for _ in range(100):
        try:
            health = request_json(BASE+'/health')
            break
        except Exception:
            time.sleep(.1)
    else:
        raise RuntimeError('UI test server did not start')
    # An actual curl request, separately from in-process API tests.
    curl = subprocess.run(['curl.exe','-sS','-o',str(output/'health.json'),'-w','%{http_code}',BASE+'/health'],capture_output=True,text=True,check=True)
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
    with urlopen(Request(f'http://127.0.0.1:{port}/json/new?{BASE}',method='PUT'),timeout=5) as response:
        tab = json.load(response)
    ws = websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=30,suppress_origin=True)
    command('Runtime.enable')
    command('Page.enable')
    command('Emulation.setDeviceMetricsOverride',{'width':1280,'height':1000,'deviceScaleFactor':1,'mobile':False})
    wait_for("document.readyState==='complete' && !!window.opensheetmusicdisplay")
    assert evaluate("mode()==='auto'")
    assert evaluate("document.querySelectorAll('input[name=mode]').length===1 && document.querySelector('input[name=mode]').type==='checkbox' && !document.querySelector('input[name=mode]').checked")
    assert evaluate("document.querySelector('.fast-option').textContent.includes('드럼만 녹음이라 빠르게 분석')")
    assert evaluate("document.querySelector('input[name=mode]').click(); mode()==='drums'")
    assert evaluate("document.querySelector('input[name=mode]').click(); mode()==='auto'")
    assert evaluate("document.getElementById('legend').textContent.includes('스몰 탐') && document.getElementById('legend').textContent.includes('미들 탐')")
    screenshot('auto-home-desktop.png')
    command('Emulation.setDeviceMetricsOverride',{'width':375,'height':844,'deviceScaleFactor':1,'mobile':True})
    assert evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
    screenshot('auto-home-mobile-375.png')
    uploads = []
    for set_name, mode in [('drums_only','drums'), ('band_mix','band')]:
        if uploads:
            evaluate("document.getElementById('restart').click(); true")
        command('Emulation.setDeviceMetricsOverride',{'width':1280,'height':1000,'deviceScaleFactor':1,'mobile':False})
        manifest = json.loads((runtime.ROOT/f'evaluation/datasets/{set_name}.json').read_text(encoding='utf-8'))
        item = next(x for x in manifest['tracks'] if x.get('duration_metadata',x.get('duration',0))>=10)
        source = runtime.ROOT/item['audio']
        if mode == 'band':
            encoded = output/'acceptance-band.mp3'
            subprocess.run([str(runtime.BIN/'ffmpeg.exe'),'-nostdin','-loglevel','error','-y','-i',str(source),'-c:a','libmp3lame','-b:a','192k',str(encoded)],check=True)
            source = encoded
        dom = command('DOM.getDocument')
        node = command('DOM.querySelector',{'nodeId':dom['root']['nodeId'],'selector':'#audioFile'})['nodeId']
        command('DOM.setFileInputFiles',{'nodeId':node,'files':[str(source)]})
        evaluate(f"document.querySelector('input[name=mode]').checked=false; document.querySelector('input[name=mode]').dispatchEvent(new Event('change')); document.getElementById('audioFile').dispatchEvent(new Event('change',{{bubbles:true}})); document.getElementById('uploadForm').requestSubmit(); true")
        wait_for("document.body.dataset.view==='result' && document.getElementById('progress').value===100 && !!document.querySelector('#score svg') && !document.getElementById('print').disabled", seconds=240)
        job_id = evaluate('currentJob')
        raw = output/'jobs'/job_id/'raw.json'
        raw_data = json.loads(raw.read_text(encoding='utf-8'))
        from backend.app.pipeline.transcribe import PREPROCESSING
        assert raw_data['preprocessing'] == PREPROCESSING
        before = hashlib.sha256(raw.read_bytes()).hexdigest()
        live_svg = evaluate("document.querySelectorAll('#score svg').length")
        state_before = request_json(f'{BASE}/api/jobs/{job_id}')
        assert state_before['mode']=='auto'
        assert state_before['selected_mode']=='band'
        assert state_before['mode_decision']['policy']=='always_separate'
        system_counts=evaluate('systemMeasureCounts()')
        assert system_counts and all(c==4 for c in system_counts[:-1]) and 1<=system_counts[-1]<=4
        evaluate("document.getElementById('bpm').value=98; document.getElementById('firstBeat').value=.25; document.getElementById('gridForm').requestSubmit(); true")
        wait_for("document.getElementById('status').textContent==='박자 보정 완료'")
        assert hashlib.sha256(raw.read_bytes()).hexdigest()==before
        state_after = request_json(f'{BASE}/api/jobs/{job_id}')
        assert state_after['revision'] == state_before['revision']+1
        assert state_after['bpm'] == 98 and state_after['first_beat'] == .25
        assert evaluate("getComputedStyle(document.getElementById('result')).display!=='none'")
        assert evaluate("!document.getElementById('xmlLink').hidden && !document.getElementById('jsonLink').hidden")
        screenshot(mode+'-desktop.png')
        evaluate("window.__printCalled=false; window.print=()=>{window.__printCalled=true}; document.getElementById('print').click(); true")
        assert evaluate('window.__printCalled===true')
        command('Emulation.setEmulatedMedia',{'media':'print'})
        assert evaluate("[...document.querySelectorAll('.no-print')].every(x=>getComputedStyle(x).display==='none')")
        assert evaluate("getComputedStyle(document.getElementById('result')).display!=='none' && !!document.querySelector('#score svg')")
        screenshot(mode+'-print.png')
        command('Emulation.setEmulatedMedia',{'media':''})
        command('Emulation.setDeviceMetricsOverride',{'width':375,'height':844,'deviceScaleFactor':1,'mobile':True})
        evaluate("window.dispatchEvent(new Event('resize')); true")
        time.sleep(.5)
        mobile_counts=evaluate('systemMeasureCounts()')
        assert mobile_counts and all(c==4 for c in mobile_counts[:-1]) and 1<=mobile_counts[-1]<=4
        assert evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
        pan = evaluate("(()=>{const x=document.querySelector('.score-scroll'); x.scrollLeft=x.scrollWidth; return x.scrollLeft>0})()")
        assert pan
        evaluate("document.querySelector('.score-scroll').scrollLeft=0; true")
        screenshot(mode+'-mobile-375.png')
        uploads.append({'mode':mode,'actual_mode':state_before['mode'],'selected_mode':state_before['selected_mode'],'source_track':item['id'],'input_format':source.suffix,'job_id':job_id,
                        'live_score_svg_pages':live_svg,'raw_sha256':before,'preprocessing':raw_data['preprocessing'],
                        'desktop_system_measure_counts':system_counts,'mobile_system_measure_counts':mobile_counts,
                        'revision_before':state_before['revision'],'revision_after':state_after['revision'],
                        'rescore_bpm':98,'rescore_first_beat':.25,'rescore_raw_sha256_unchanged':True,
                        'print_button_wiring':True,'print_css':True,'mobile_viewport':375,'body_horizontal_overflow':False,
                        'score_horizontal_scroll_works':pan})
    # Check all glyphs with a declared synthetic notation fixture, separate from real API acceptance.
    command('Emulation.setDeviceMetricsOverride',{'width':1280,'height':1000,'deviceScaleFactor':1,'mobile':False})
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
    command('Emulation.setDeviceMetricsOverride',{'width':375,'height':844,'deviceScaleFactor':1,'mobile':True})
    evaluate("window.dispatchEvent(new Event('resize')); true")
    time.sleep(.5)
    assert evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth')
    screenshot('mobile-375.png')
    pan = evaluate("(()=>{const x=document.querySelector('.score-scroll'); x.scrollLeft=x.scrollWidth; return x.scrollLeft>0})()")
    assert pan
    screenshot('mobile-scroll-right.png')
    assert not exceptions,exceptions
    report = {'health_http':int(curl.stdout),'base_url':BASE,'browser':command('Browser.getVersion'),
              'real_wav_upload':True,'real_band_mp3_upload':True,'uploads':uploads,'job_id':job_id,'live_score_svg_pages':live_svg,
              'rescore_bpm':98,'rescore_raw_sha256_unchanged':True,'score_horizontal_scroll_works':pan,
              'synthetic_instrument_fixture':len(INSTRUMENTS),'mobile_viewport':375,'body_horizontal_overflow':False,
              'print_button_wiring':True,'print_css':True,'physical_printer':'not tested',
              'ios_safari':'not tested','javascript_exceptions':exceptions,
              'screenshots':[str(p.relative_to(runtime.ROOT)).replace('\\','/') for p in sorted((runtime.ROOT/'docs/ai/results/screens').glob('round02-fix-*.png'))]}
    (runtime.ROOT/'docs/verification/round-02-fix-browser.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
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
