"""Chrome audio-clock checks and WebKit layout checks at the four Safari sizes."""
from bisect import bisect_left
import hashlib
import json
import sys

import numpy as np
from playwright.sync_api import sync_playwright

from scripts import round_f3_browser as qa
from scripts import round_f4_browser as previous
from scripts.listen_sync_probe import measure
from scripts.round_f5_eval import OUT, CHROME, jobs


def layout_state(page):
    layout=page.evaluate(qa.MEASURE)
    layout['messageOverlap']=page.evaluate("""() => {
      const a=alignStatus.getBoundingClientRect(), b=document.querySelector('.score-scroll').getBoundingClientRect();
      return Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left))*
             Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top));
    }""")
    return layout


def select_file(page, name):
    page.locator('#liveFile').set_input_files(str(OUT/name))
    page.wait_for_function("alignStatus.textContent && !alignStatus.textContent.includes('맞추는 중')")
    return page.locator('#alignStatus').inner_text()


def playback(page, truth):
    page.evaluate("""() => {
      liveMeasure.value=4;liveEndMeasure.value=5;liveLoop.checked=true;liveLead.value=0;
      liveDetailed.checked=false;livePlay.click();
    }""")
    groups=[]
    for lap in range(3):
        page.wait_for_function('n=>liveTest.running&&liveTelemetry.cycle===n&&liveTest.context.currentTime>liveTest.plan.endTime-.35',
                               arg=lap,timeout=40000)
        groups.append(page.evaluate('({...liveTelemetry, lit:document.querySelectorAll(".note-now").length})'))
    page.evaluate("""() => {liveSeek.value=+liveTelemetry.fileStart+.7;liveSeek.dispatchEvent(new Event('change'));}""")
    page.wait_for_function('Math.abs(liveTelemetry.fileStart-(+liveSeek.value))<2 && liveTelemetry.fileStart>window.priorStart+.6 && liveTelemetry.cursorSamples.length>30')
    groups.append(page.evaluate('({...liveTelemetry})'))
    page.locator('.bar-targets button[data-bar="5"]').click()
    page.wait_for_function('liveTelemetry.fileStart>window.priorStart+1.5 && liveTest.context.currentTime-liveTelemetry.fileAt>1.5')
    groups.append(page.evaluate('({...liveTelemetry})'))
    page.click('#liveStop')
    page.wait_for_function('!liveTest.running')
    page.wait_for_selector('.bar-targets button[data-bar="1"]',state='attached')
    errors=[]
    counts=[]
    for group in groups:
        samples=group['cursorSamples']
        stamps=[s['ctxTime'] for s in samples]
        before=len(errors)
        for tick,t in truth:
            at=group['fileAt']+t-group['fileStart']
            i=bisect_left(stamps,at)
            if at<group['fileAt'] or not 0<i<len(stamps):
                continue
            a,b=samples[i-1:i+1]
            tick_at=np.interp(at,[a['ctxTime'],b['ctxTime']],[a['tick'],b['tick']])
            errors.append(abs(tick_at-tick))
        counts.append(len(errors)-before)
    return dict(attacks=counts,starts=[g['fileStart'] for g in groups],median=float(np.median(errors)),
                maximum=max(errors),laps=[g['cycle'] for g in groups],highlighted=[g.get('lit') for g in groups[:3]])


def main():
    qa.OUT=previous.OUT=OUT
    job=jobs()[1].parent.name
    truth=json.loads((OUT/'probe.json').read_bytes())
    with (OUT/'four-minutes.wav').open('rb') as audio:
        fingerprint=hashlib.file_digest(audio,'sha256').hexdigest()
    benchmark=OUT/f'benchmark-{fingerprint[:12]}.json'
    report={}
    def save():
        (OUT/'browser.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    with qa.server(sys.executable),sync_playwright() as pw:
        for engine in ['chrome','webkit']:
            browser=pw.chromium.launch(executable_path=CHROME,args=['--disable-gpu']) if engine=='chrome' else pw.webkit.launch()
            for i,(width,height) in enumerate(qa.SIZES):
                page=browser.new_page(viewport=dict(width=width,height=height),is_mobile=True,has_touch=True)
                exceptions=[]
                page.on('pageerror',lambda error:exceptions.append(str(error)))
                page.goto(qa.URL+'/live.html?job='+job)
                page.wait_for_selector('.bar-targets button')
                page.click('#dockToggle')
                if i==0 and engine=='chrome' and not benchmark.exists():
                    page.evaluate("""() => {
                      window.changes=[];
                      new MutationObserver(()=>changes.push([performance.now(),alignStatus.textContent])).observe(alignStatus,{childList:true});
                    }""")
                    for label in ['cold','warm']:
                        page.locator('#liveFile').set_input_files([])
                        begin=page.evaluate('performance.now()')
                        status=select_file(page,'four-minutes.wav')
                        updates=page.evaluate('changes.splice(0)')
                        elapsed=(updates[-1][0]-begin)/1000
                        report[label]=dict(status=status,seconds=elapsed,updates=updates)
                        save()
                    benchmark.write_text(json.dumps(report,ensure_ascii=False),encoding='utf8')
                # Hold the cache lookup while measuring the pending layout.
                page.evaluate("""() => {
                    const original=window.fetch;
                    const held=new Promise(r=>window.releaseLookup=r);
                    window.fetch=async (...args)=>{
                      if(String(args[0]).includes('/file-alignment/'))await held;
                      return original(...args);
                    };
                }""")
                page.locator('#liveFile').set_input_files(str(OUT/'probe.wav'))
                page.wait_for_function("alignStatus.textContent.includes('맞추는 중')")
                progress=layout_state(page)
                page.screenshot(path=OUT/f'{engine}-progress-{width}x{height}.png')
                page.evaluate('releaseLookup()')
                page.wait_for_function("alignStatus.textContent.includes('맞춤 완료')")
                status=page.locator('#alignStatus').inner_text()
                layout=layout_state(page)
                page.screenshot(path=OUT/f'{engine}-{width}x{height}.png')
                report.setdefault(engine,[]).append(dict(size=[width,height],status=status,layout=layout,progress=progress,errors=exceptions))
                save()
                if engine=='chrome' and i==0:
                    page.evaluate('window.priorStart=0')
                    # Capture the actual mapped source offset at the start of lap one.
                    page.evaluate("""window.take=setInterval(()=>{if(liveTest.running&&liveTelemetry.fileStart!=null){window.priorStart=liveTelemetry.fileStart;clearInterval(take);}},20)""")
                    report['sync']=playback(page,truth['truth'])
                    save()
                    page.evaluate("""() => {
                        liveOffset.value=3;liveOffset.dispatchEvent(new Event('input'));
                        liveStartBpm.value=99;liveStartBpm.dispatchEvent(new Event('input'));
                        livePlay.click();
                    }""")
                    page.wait_for_function('liveTest.running')
                    report['manual']=page.evaluate('({offset:liveTelemetry.fileStart,bpm:liveTest.plan.bpm,status:alignStatus.textContent})')
                    page.click('#liveStop')
                    page.wait_for_function('!liveTest.running&&!alignAgain.disabled')
                    page.wait_for_selector('.bar-targets button[data-bar="1"]',state='attached')
                    with page.expect_response(lambda r:'refresh=true' in r.url and r.request.method=='POST') as refresh:
                        page.evaluate('alignAgain.click()')
                    page.wait_for_function("alignStatus.textContent.includes('맞춤 완료')")
                    report['retry']=refresh.value.status
                    page.evaluate("""() => {liveLoop.checked=false;liveMeasure.value=1;liveLead.value=0;}""")
                    report['listen']=measure(page)
                    save()
                page.context.close()
            browser.close()
        # Existing microphone regression, using the explicitly selected Chrome installation.
        previous.check_microphone(pw,job,CHROME)


if __name__=='__main__':
    main()
