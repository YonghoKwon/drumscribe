"""Two-width CDP acceptance; uses only the isolated jobs from round_f1_scores."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from uuid import uuid4
import websocket
from scripts.round06_browser_smoke import Headless

OUT=Path('var/qa/f1').resolve()
URL='http://127.0.0.1:8810'


def wait_for(fn,timeout=30):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        try:
            if value:=fn():
                return value
        except OSError:
            pass
        time.sleep(.1)
    raise TimeoutError(str(fn))


def start(stack,args,log):
    process=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,
        env={**os.environ,'CUDA_VISIBLE_DEVICES':'-1','PYTHONUTF8':'1'},
        creationflags=subprocess.CREATE_NO_WINDOW)
    def close():
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=30)
    stack.callback(close)
    return process


def main():
    rows=json.loads((OUT/'api/report.json').read_text(encoding='utf8'))
    jid=rows[-1]['job']
    for port in [8810,8811]:
        with socket.socket() as sock:
            assert sock.connect_ex(('127.0.0.1',port))!=0
    with ExitStack() as stack:
        log=stack.enter_context((OUT/'browser.log').open('wb'))
        start(stack,[sys.executable,'scripts/isolated_server.py','--port','8810','--job-root',str(OUT/'api')],log)
        wait_for(lambda:urlopen(URL+'/health').status==200)
        profile=OUT/('chrome-'+uuid4().hex)
        start(stack,['C:/Program Files/Google/Chrome/Application/chrome.exe','--headless=new','--disable-gpu',
            '--no-first-run','--disable-sync','--disable-background-networking','--remote-debugging-port=8811',
            '--user-data-dir='+str(profile),'--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream',
            '--autoplay-policy=no-user-gesture-required','about:blank'],log)
        tab=wait_for(lambda:json.load(urlopen('http://127.0.0.1:8811/json/list')))[0]
        b=Headless.__new__(Headless)
        b.counter=0;b.exceptions=[]
        b.ws=websocket.create_connection(tab['webSocketDebuggerUrl'],timeout=30,suppress_origin=True)
        stack.callback(b.ws.close)
        b.command('Runtime.enable');b.command('Page.enable')
        def go(path):
            b.command('Page.navigate',dict(url=URL+path))
            b.wait("document.readyState==='complete'",30)
        def key(name):
            for kind in ['keyDown','keyUp']:
                b.command('Input.dispatchKeyEvent',dict(type=kind,key=name))
        def click(control):
            point=b.js(f"(()=>{{const e=document.getElementById('{control}');e.scrollIntoView({{block:'center'}});const r=e.getBoundingClientRect();return {{x:r.x+r.width/2,y:r.y+r.height/2}}}})()")
            for kind in ['mousePressed','mouseReleased']:
                b.command('Input.dispatchMouseEvent',{**point,'type':kind,'button':'left','clickCount':1})
        results=[]
        for width in [393,1024]:
            row={'width':width}
            b.command('Emulation.setDeviceMetricsOverride',dict(width=width,height=852,deviceScaleFactor=1,mobile=True))
            go('/live.html?job='+jid)
            b.wait("!!window.liveTest && !liveControls.hidden && location.search.includes('job=') && !!document.querySelector('#liveMarks')",40)
            b.js("liveLead.value=0;liveEndMeasure.value=1;liveLoop.checked=true;liveLoopPercent.value=120;true")
            # Record actual Web Audio source start times in an offline context.
            row['audio_schedule']=b.js("""(async()=>{
              const {BeatPlan}=await import('/timing-engine.mjs');
              const {scoreSchedule,drumSynth}=await import('/score-audio.mjs');
              const audio=new OfflineAudioContext(1,44100*6,44100);
              const starts=[],create=audio.createOscillator.bind(audio);
              audio.createOscillator=()=>{
                const osc=create(),start=osc.start.bind(osc);
                osc.start=t=>{starts.push(t);start(t);};return osc;
              };
              const play=drumSynth(audio,audio.destination);
              const hits=[{instrument:'kick',grid_tick:8,ghost:true},
                {instrument:'kick',grid_tick:12,accent:true},{instrument:'high_tom',grid_tick:14,subtick:1}];
              for(const startTime of [.5,3]){
                const plan=new BeatPlan({bpm:120,startTime,bars:[{length:4,bpm:120},{length:4,bpm:60}]});
                const pump=scoreSchedule(hits,plan,8,16,play);
                for(let now=startTime-.25;now<plan.endTime;now+=.025)pump(now);
              }
              const rendered=(await audio.startRendering()).getChannelData(0);
              const peak=t=>Math.max(...rendered.slice(Math.round(t*44100),Math.round(t*44100)+2205));
              const expected=[.5,1,1.625,3,3.5,4.125];
              return {count:starts.length,max_ms:Math.max(...expected.map((t,i)=>1000*Math.abs(t-starts[i]))),
                dynamics:peak(.5)>0&&peak(1)>peak(.5)};
            })()""")
            assert row['audio_schedule']['count']==6 and row['audio_schedule']['max_ms']<=1 and row['audio_schedule']['dynamics']
            if b.js("document.querySelector('#dockOptions')?.hidden===true"):
                click('dockToggle')
            click('liveListen')
            b.wait("liveTest.running && liveLoopStatus.textContent.startsWith('2회차')",12)
            row['listening']=b.js("({judgments:liveTelemetry.paintEvents.length,onsets:liveTelemetry.onsets.length,follower:liveTest.follower,notice:liveStatus.textContent,cursor:!!document.querySelector('.live-reference')})")
            assert row['listening']==dict(judgments=0,onsets=0,follower=None,notice='듣기 중에는 점검하지 않아요',cursor=True),row
            click('liveStop')
            b.wait("!liveTest.running && !liveListen.disabled",8)
            key('PageDown');b.wait("liveMeasure.value==='2'",8)
            time.sleep(.25)
            key(' ');b.wait("liveTest.running",8)
            key('Enter');b.wait("!liveTest.running && !liveListen.disabled",8)
            row['live_pedal']=True
            assert b.js("!monitorScore.checked && monitorScore.disabled")
            b.js("headphones.click();monitorScore.click();liveDetailed.checked=false;liveLoop.checked=false;true")
            assert b.js("monitorScore.checked && !monitorWarning.hidden")
            click('liveMic')
            b.wait("liveTest.running && !!liveTest.follower && !!liveTest.timing",12)
            click('liveStop')
            b.wait("!liveTest.running && !liveListen.disabled",8)
            row['headphone_monitor']=True
            go('/beat.html');b.wait("!!window.beatTest",8)
            key('ArrowDown');b.wait("beatStartBar.value==='2'",8)
            key(' ');b.wait("beatTest.running",10)
            key('Enter');b.wait("!beatTest.running && beatStatus.textContent.includes('마쳤')",8)
            row['beat_pedal']=True
            for kind,path,control in [('pdf','/scores.html?score='+rows[0]['score'],'pdfMidi'),('transcription','/','midiLink')]:
                go(path)
                if kind=='transcription':
                    # Seed the completed job into the same poll/render entry used after an upload.
                    b.js(f"currentJob='{jid}';poll(currentJob)")
                    # Download links are inside the file disclosure.
                    b.js("midiLink.closest('details')?.setAttribute('open','');true")
                b.wait(f"!document.getElementById('{control}').hidden && !!document.getElementById('{control}').href",30)
                target=profile/f'downloads-{width}-{kind}';target.mkdir()
                b.command('Browser.setDownloadBehavior',dict(behavior='allow',downloadPath=str(target)))
                click(control)
                downloaded=wait_for(lambda:next(target.glob('*.mid'),None))
                assert downloaded.read_bytes().startswith(b'MThd')
                row[kind]=downloaded.name
            assert not b.exceptions,b.exceptions
            results.append(row)
            print(row,flush=True)
        (OUT/'browser.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
        b.command('Browser.close')


if __name__=='__main__':
    main()
