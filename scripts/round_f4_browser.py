"""Check loop selection, three audio laps and four Safari viewport sizes."""
import json
import sys
import wave
from pathlib import Path
from playwright.sync_api import sync_playwright
from scripts import round_f3_browser as qa
from scripts.listen_sync_probe import measure

OUT = Path('var/qa/round-f4').resolve()


def check(browser, job, width, height, audio, probe):
    page = browser.new_page(viewport=dict(width=width,height=height), has_touch=True, is_mobile=True)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(qa.URL+'/live.html?job='+job)
    def tap(n):
        page.locator(f'.bar-targets [data-bar="{n}"]').tap()
    def selection():
        return page.evaluate('[+liveMeasure.value,+liveEndMeasure.value,liveLoop.checked]')
    tap(4)
    assert selection() == [4,4,False]
    tap(2)
    assert selection() == [2,4,True]
    assert page.locator('.in-loop').count() == 2
    page.tap('#rangeClear')
    assert page.locator('#loopTools').is_hidden() and not page.locator('.bar-targets .selected').count()
    tap(2)
    tap(2)
    assert selection() == [2,2,True]
    page.tap('#loopToggle')
    assert selection() == [2,2,False]
    page.tap('#loopToggle')
    page.select_option('#rangeSpeed','100')
    sync = None
    if audio:
        page.tap('#rangeListen')
        page.wait_for_function("lapNumber.textContent==='1회째'")
        page.select_option('#rangeSpeed','120')
        tap(3)
        tap(4)
        assert selection() == [3,4,True]
        assert page.evaluate('liveTest.plan.startBar') == 2
        page.wait_for_function("lapNumber.textContent==='2회째' && liveTest.plan.startBar===3")
        assert page.evaluate('liveTest.plan.leadBars===0 && Math.abs(liveTest.plan.bpm-(+liveScoreBpm.textContent)*1.2)<.1')
    layout = page.evaluate(qa.MEASURE)
    page.screenshot(path=OUT/f'{"chrome" if audio else "webkit"}-{width}x{height}.png')
    assert layout['overlap'] == layout['overflow'] == layout['scoreOverflow'] == 0 and not layout['small'], layout
    if probe:
        page.tap('#liveStop')
        page.tap('#rangeClear')
        sync = measure(page,33,34)
    assert not errors, errors
    page.context.close()
    return dict(size=[width,height],layout=layout,errors=errors,sync=sync)


def check_microphone(pw, job, chrome=None):
    silence=OUT/'mic-silence.wav'
    with wave.open(str(silence),'wb') as stream:
        stream.setparams((1,2,44100,0,'NONE','NONE'))
        stream.writeframes(bytes(2*44100*10))
    browser=pw.chromium.launch(channel='chrome' if chrome is None else None,executable_path=chrome,args=['--disable-gpu','--use-fake-device-for-media-stream',
        '--use-fake-ui-for-media-stream','--use-file-for-fake-audio-capture='+str(silence)])
    page=browser.new_page()
    page.goto(qa.URL+'/live.html?job='+job)
    page.wait_for_selector('.bar-targets button')
    page.evaluate("""() => {
        liveLoop.checked=true;liveEndMeasure.value=1;liveLoopPercent.value=100;
        livePassRatio.value=90;liveStepBpm.value=5;liveDetailed.checked=false;
        liveMic.click();
    }""")
    page.wait_for_function("liveLoopStatus.textContent.startsWith('2회차')",timeout=30000)
    # A silent microphone must retain the first tempo. Inject one on-grid timing
    # observation in lap two to exercise the pass branch deterministically.
    page.evaluate("liveTest.timing.hit({time:liveTest.plan.startTime})")
    page.wait_for_function("liveLoopStatus.textContent.startsWith('3회차')",timeout=30000)
    result=page.evaluate("""() => ({cycles:liveTest.cycles, bpm:liveTest.timing.targetBpm,
        lead:liveTest.plan.leadBars, microphone:!!liveTest.follower && liveSeek.closest('.timeline').hidden})""")
    first,second=result['cycles']
    assert first['hits']==0 and first['bpm']==second['bpm']
    assert second['ok_ratio']>=.9 and result['bpm']==second['bpm']+5
    assert result['lead']==1 and result['microphone']
    page.click('#liveStop')
    page.wait_for_function('!liveTest.running')
    (OUT/'mic.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    browser.close()


if __name__ == '__main__':
    jobs=json.loads((OUT/'api/report.json').read_text(encoding='utf8'))
    job=next(row['job'] for row in jobs if row['title']=='그대만 있다면.pdf')
    qa.OUT=OUT
    with qa.server(sys.executable), sync_playwright() as pw:
        check_microphone(pw,job)
        for engine,audio in [('chrome',True),('webkit',False)]:
            browser=pw.chromium.launch(channel='chrome',args=['--disable-gpu']) if audio else pw.webkit.launch()
            rows=[]
            for i,(w,h) in enumerate(qa.SIZES):
                rows.append(check(browser,job,w,h,audio,audio and i==0))
                (OUT/(engine+'.json')).write_text(json.dumps(rows,indent=2),encoding='utf8')
            browser.close()
