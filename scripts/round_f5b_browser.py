"""Measure the actual file-selection and playback paths on the two specified scores."""
import json
from pathlib import Path
import sys

import numpy as np
from playwright.sync_api import sync_playwright

from scripts import round_f3_browser as qa, round_f4_browser as mic, round_f5_browser as f5
from scripts.listen_sync_probe import measure

OUT = Path('var/qa/round-f5b').resolve()
VIDEO = Path('C:/Project/drumscribe/var/uploads/1082d84aaaee4e98a1f68107f935594e.mp4')
SONG = '4d39603dbed642e6b2439d15b24cc0e5'
OTHER = '58955b58036344f2a8dcf557436295b0'
report = {}


def save():
    (OUT/'browser.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf8')


def open_page(browser, job):
    page = browser.new_page(viewport=dict(width=393,height=660),is_mobile=True,has_touch=True)
    page.on('pageerror', lambda error: report.setdefault('exceptions', []).append(str(error)))
    page.goto(qa.URL+'/live.html?job='+job)
    page.wait_for_selector('.bar-targets button')
    page.click('#dockToggle')
    page.evaluate("""() => {
      window.messages=[];
      new MutationObserver(()=>messages.push([performance.now(),alignStatus.textContent]))
        .observe(alignStatus,{childList:true});
    }""")
    return page


def select(page, source):
    page.locator('#liveFile').set_input_files([])
    page.evaluate('window.messages=[];window.began=performance.now()')
    page.locator('#liveFile').set_input_files(str(source))


def terminal(page):
    page.wait_for_function("/맞춤 완료|불확실|맞춤 실패/.test(alignStatus.textContent)",timeout=600000)
    return page.evaluate("""() => ({status:alignStatus.textContent,
      seconds:(messages.at(-1)[0]-began)/1000,messages})""")


def capture(page, engine, phase):
    for width,height in qa.SIZES:
        page.set_viewport_size(dict(width=width,height=height))
        page.wait_for_timeout(250)
        layout=f5.layout_state(page)
        status=page.locator('#alignStatus').inner_text()
        page.screenshot(path=OUT/f'{engine}-{phase}-{width}x{height}.png')
        report.setdefault('layouts',[]).append(dict(engine=engine,phase=phase,width=width,height=height,
                                                     status=status,layout=layout))
    save()


def real(browser, engine, job, cold):
    page=open_page(browser,job)
    select(page,VIDEO)
    if cold:
        page.wait_for_function("alignStatus.textContent.includes('정밀하게')",timeout=90000)
        capture(page,engine,'progress')
        if engine=='chrome':
            page.evaluate('liveDetailed.checked=false;liveLead.value=0;livePlay.click()')
            page.wait_for_function('liveTest.running')
            report['during']=page.evaluate('({start:liveTelemetry.fileStart,status:alignStatus.textContent})')
            page.evaluate('liveStop.click()')
            page.wait_for_function('!liveTest.running')
    result=terminal(page)
    report[f'{engine}-{job}']=result
    capture(page,engine,'complete' if job==SONG else 'uncertain')
    if engine=='chrome' and job==SONG:
        select(page,VIDEO)
        report['warm']=terminal(page)
        save()
        page.evaluate('liveLead.value=0;liveDetailed.checked=false;liveLoop.checked=false;livePlay.click()')
        page.wait_for_function('liveTest.running&&liveTest.context.currentTime>=liveTelemetry.fileAt+30.3',timeout=60000)
        data=page.evaluate('({fileAt:liveTelemetry.fileAt,fileStart:liveTelemetry.fileStart,samples:liveTelemetry.cursorSamples})')
        (OUT/'cursor.json').write_text(json.dumps(data))
        errors=[abs(p['tick']-(data['fileStart']+p['ctxTime']-data['fileAt']-4.3202)*88/15)
                for p in data['samples'] if 0<=p['ctxTime']-data['fileAt']<=30]
        report['realCursor']=dict(samples=len(errors),median=float(np.median(errors)),maximum=max(errors))
        page.evaluate('liveStop.click()')
        page.wait_for_function('!liveTest.running')
    save()
    page.context.close()


def regression(browser,pw):
    page=open_page(browser,OTHER)
    select(page,OUT/'probe.wav')
    report['probeStatus']=terminal(page)['status']
    page.evaluate("""window.priorStart=0;window.take=setInterval(()=>{
      if(liveTest.running&&liveTelemetry.fileStart!=null){window.priorStart=liveTelemetry.fileStart;clearInterval(take);}
    },20)""")
    report['sync']=f5.playback(page,json.loads((OUT/'probe.json').read_bytes())['truth'])
    page.evaluate('liveLoop.checked=false;liveMeasure.value=1;liveLead.value=0')
    report['listen']=measure(page)
    save()
    page.context.close()
    mic.check_microphone(pw,OTHER,f5.CHROME)


if __name__ == '__main__':
    qa.OUT=mic.OUT=OUT
    with qa.server(sys.executable),sync_playwright() as pw:
        chrome=pw.chromium.launch(executable_path=f5.CHROME,args=['--disable-gpu'])
        webkit=pw.webkit.launch()
        real(chrome,'chrome',SONG,True)
        real(webkit,'webkit',OTHER,True)
        real(webkit,'webkit',SONG,False)
        real(chrome,'chrome',OTHER,False)
        regression(chrome,pw)
