"""Headless practice stand acceptance. Run after round_f1_scores into OUT/api."""
import base64
from contextlib import ExitStack
import json
from pathlib import Path
import socket
import sys
import time
import wave
from urllib.request import urlopen
from uuid import uuid4

import websocket
from scripts.round_f1_browser import Headless, start, wait_for

OUT = Path('var/qa/round-f2').resolve()
URL = 'http://127.0.0.1:8832'


def main(phase):
    job = json.loads((OUT/'api/report.json').read_text(encoding='utf8'))[0]['job']
    for port in [8832, 8833]:
        with socket.socket() as sock:
            assert sock.connect_ex(('127.0.0.1', port)) != 0
    with ExitStack() as stack:
        log = stack.enter_context((OUT/'browser.log').open('ab'))
        start(stack, [sys.executable, 'scripts/isolated_server.py', '--port', '8832',
                      '--job-root', str(OUT/'api')], log)
        wait_for(lambda: urlopen(URL+'/health').status == 200)
        start(stack, ['C:/Program Files/Google/Chrome/Application/chrome.exe', '--headless=new',
                      '--disable-gpu', '--disable-sync', '--disable-background-networking',
                      '--user-data-dir='+str(OUT/('chrome-'+uuid4().hex)), '--remote-debugging-port=8833',
                      '--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream',
                      '--autoplay-policy=no-user-gesture-required', 'about:blank'], log)
        tab = wait_for(lambda: json.load(urlopen('http://127.0.0.1:8833/json/list')))[0]
        b = Headless.__new__(Headless)
        b.counter, b.exceptions = 0, []
        b.ws = websocket.create_connection(tab['webSocketDebuggerUrl'], timeout=90, suppress_origin=True)
        stack.callback(b.ws.close)
        b.command('Runtime.enable')
        b.command('Page.enable')
        rows = []
        for width, height in [(1180,820), (820,1180), (852,393), (393,852)]:
            b.command('Emulation.setDeviceMetricsOverride', dict(width=width, height=height, deviceScaleFactor=1, mobile=True))
            b.command('Page.navigate', dict(url=URL+'/live.html?job='+job))
            b.wait("document.readyState==='complete' && !!document.querySelector('#liveMarks')", 60)
            measure = """(()=>{
              const r=document.querySelector('.score-scroll').getBoundingClientRect();
              const dock=liveControls.getBoundingClientRect();
              const h=Math.max(0,Math.min(r.bottom,dock.top,innerHeight)-Math.max(0,r.top));
              const controls=[...document.querySelectorAll('button,a,select,input,summary,label[for]')]
                .filter(e=>!e.closest('dialog') && !e.matches('.visually-hidden') && e.getBoundingClientRect().width>0);
              return {width:innerWidth,height:innerHeight,overflow:document.documentElement.scrollWidth-document.documentElement.clientWidth,
                scorePercent:+(100*h*Math.min(innerWidth,r.width)/innerWidth/innerHeight).toFixed(1),
                small:controls.filter(e=>Math.min(e.getBoundingClientRect().width,e.getBoundingClientRect().height)<43.99).map(e=>e.id||e.textContent.trim())};
            })()"""
            row = b.js(measure)
            png = b.command('Page.captureScreenshot', dict(format='png', captureBeyondViewport=False))
            (OUT/f'{phase}-{width}x{height}.png').write_bytes(base64.b64decode(png['data']))
            if phase == 'after':
                assert row['overflow'] == 0 and not row['small'], row
                if width > height:
                    assert row['scorePercent'] > 50, row
                safe = dict(top=12, left=32, right=32, bottom=18)
                b.command('Emulation.setSafeAreaInsetsOverride', dict(insets=safe))
                inset = b.js("""(()=>{
                    const css=getComputedStyle(document.body), dock=liveControls.getBoundingClientRect();
                    const ref=liveReference.getBoundingClientRect();
                    return {padding:['Top','Left','Right','Bottom'].map(k=>parseFloat(css['padding'+k])),
                      dock:[dock.left,innerWidth-dock.right,innerHeight-dock.bottom],
                      picker:document.elementFromPoint(ref.right-10,ref.top+22)===liveReference,
                      overflow:document.documentElement.scrollWidth-document.documentElement.clientWidth};
                })()""")
                assert inset['padding']==[12,32,32,18] and min(inset['dock'][:2])>=32 and inset['dock'][2]>=18 and inset['picker'] and not inset['overflow'], inset
                row['safe'] = inset
                b.command('Emulation.setSafeAreaInsetsOverride', dict(insets={}))
                b.js("liveLead.value=0;liveListen.click()")
                b.wait("liveTest.running && !!document.querySelector('.live-reference')",20)
                playing = b.js(measure)
                assert not playing['small'] and not playing['overflow'], playing
                if width > height:
                    assert playing['scorePercent']>50, playing
                row['playingScorePercent'] = playing['scorePercent']
                png = b.command('Page.captureScreenshot',dict(format='png',captureBeyondViewport=False))
                (OUT/f'playing-{width}x{height}.png').write_bytes(base64.b64decode(png['data']))
                b.js("liveStop.click()")
                b.wait("!liveTest.running && !liveListen.disabled")
                time.sleep(.2)
            rows.append(row)
        (OUT/f'{phase}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
        print(rows, b.exceptions, flush=True)
        if phase == 'after':
            check(b)
        assert not b.exceptions, b.exceptions
        b.command('Browser.close')


def check(b):
    audio = b.js(Path('tests/round_f2_audio.js').read_text(encoding='utf8'))
    (OUT/'audio.json').write_text(json.dumps(audio,indent=2),encoding='utf8')
    def click(id):
        b.js(f"document.getElementById('{id}').click()")
    def bar(number, hold=False):
        selector = f".bar-targets [data-bar='{number}']"
        point = b.js(f"""(()=>{{
          const el=document.querySelector({json.dumps(selector)});
          el.scrollIntoView({{block:'center'}});
          const r=el.getBoundingClientRect();return {{x:r.left+r.width/2,y:r.top+r.height/2}};
        }})()""")
        for event in ['mousePressed','mouseReleased']:
            b.command('Input.dispatchMouseEvent', {**point, 'type':event,'button':'left','clickCount':1})
            if hold and event=='mousePressed':
                time.sleep(.7)
    def stop():
        click('liveStop')
        b.wait("!liveTest.running && !liveListen.disabled && liveError.hidden",20)
        time.sleep(.5)
    def pause_seek(target):
        click('livePause')
        b.wait("liveTest.context.state==='suspended'")
        before = b.js("liveTest.context.currentTime")
        time.sleep(.3)
        assert b.js("liveTest.context.currentTime")==before
        b.js(f"liveSeek.value={target};liveSeek.dispatchEvent(new Event('input'));liveSeek.dispatchEvent(new Event('change'))")
        b.wait(f"liveTest.context?.state==='suspended' && Math.abs(Number(liveSeek.value)-{target})<.35",20)
        click('livePause')
        b.wait("liveTest.context.state==='running'")
    if b.js("document.querySelector('#dockOptions')?.hidden===true"):
        click('dockToggle')
    bar(2)
    assert b.js("liveMeasure.value==='2' && document.querySelector('.bar-targets .selected').dataset.bar==='2'")
    bar(4)
    assert b.js("liveLoop.checked && liveEndMeasure.value==='4'")
    bar(3, True)
    assert b.js("liveEndMeasure.value==='3'")
    b.js("liveLead.value=0;liveLoopPercent.value=120;liveDetailed.checked=false")
    click('liveListen')
    b.wait("liveTest.running && liveError.hidden",20)
    bar(3)
    b.wait("liveTest.running && liveCountBar.textContent==='3마디'",20)
    target = b.js("Number(liveSeek.value)")
    pause_seek(target-.5)
    b.wait("liveLoopStatus.textContent.startsWith('2회차')",20)
    assert b.js("!liveTest.follower && !liveTelemetry.paintEvents.length && !liveTelemetry.onsets.length")
    stop()
    b.js("liveLoop.checked=false;liveMeasure.value=1;liveLoop.dispatchEvent(new Event('change'))")
    time.sleep(.6)
    source = OUT/'transport.wav'
    with wave.open(str(source),'wb') as wav:
        wav.setparams((1,2,44100,0,'NONE','NONE'))
        wav.writeframes(bytes(44100*2*18))
    b.upload('#liveFile',source)
    click('livePlay')
    b.wait("liveTest.running && !!liveTest.follower && !livePause.closest('.timeline').hidden",20)
    pause_seek(5.25)
    # Drag the native range track with a real pointer and verify its audio clock.
    click('livePause')
    b.wait("liveTest.context.state==='suspended'")
    track = b.js("(()=>{const r=liveSeek.getBoundingClientRect();return {x:r.x,y:r.y+r.height/2,w:r.width}})()")
    x, y, width = track['x'], track['y'], track['w']
    for kind, fraction in [('mousePressed',.31),('mouseMoved',.55),('mouseReleased',.55)]:
        b.command('Input.dispatchMouseEvent',dict(type=kind,x=x+fraction*width,y=y,button='left',buttons=0 if kind=='mouseReleased' else 1))
    b.wait("liveTest.context?.state==='suspended' && Number(liveSeek.value)>8.5 && Number(liveSeek.value)<11",20)
    click('livePause')
    b.wait("Number(liveSeek.value)>5.5",10)
    stop()
    b.js("liveLoop.checked=true;liveEndMeasure.value=2;liveLoopPercent.value=120;liveStepBpm.value=0")
    click('livePlay')
    b.wait("liveTest.running && liveLoopStatus.textContent.startsWith('1회차')",20)
    assert b.js("liveSeek.closest('.timeline').classList.contains('looping')")
    b.wait("liveLoopStatus.textContent.startsWith('2회차') && liveTest.running",20)
    stop()
    b.js("liveLoop.checked=false")
    click('liveMic')
    b.wait("liveTest.running && !!liveTest.follower",20)
    assert b.js("liveSeek.closest('.timeline').hidden && [...document.querySelectorAll('.bar-targets button')].every(x=>x.disabled)")
    bar(2)
    assert b.js("liveMeasure.value==='1'")
    stop()
    assert b.js("liveError.hidden")
    before = b.js("liveTest.renderer.Zoom")
    b.js("document.querySelector('[data-sheet=liveSheet]').click();liveZoom.value='large';liveZoom.dispatchEvent(new Event('change'))")
    assert b.js("liveTest.renderer.Zoom") > before
    small = b.js('''[...liveSheet.querySelectorAll('button,input,select,summary')].filter(e=>!e.hidden&&e.getBoundingClientRect().width)
      .map(e=>e.closest('label')||e).filter(e=>Math.min(e.getBoundingClientRect().width,e.getBoundingClientRect().height)<43.99).map(e=>e.textContent)''')
    assert not small, small
    b.js("liveSheet.close();dockToggle.click()")
    assert b.js("dockToggle.getAttribute('aria-expanded')==='false' && !liveMic.getBoundingClientRect().width")
    click('dockToggle')
    b.command('Emulation.setEmulatedMedia', dict(features=[dict(name='prefers-color-scheme',value='dark')]))
    assert b.js("getComputedStyle(document.body).colorScheme==='dark'")
    print('audio, seek, pause, bar, loop, mic lock passed', flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
