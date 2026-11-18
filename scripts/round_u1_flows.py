"""Exercise browser workflows on the isolated ROUND-U1 server with CPU inference."""
import argparse
import json

from playwright.sync_api import expect, sync_playwright
from scripts.round_u1_browser import OUT, URL
from pathlib import Path
from scripts.round07_fixture import vector_pdf
from scripts.round11_fixture import outline_pdf
from scripts.round_s1_raster import raster_pdf

FIXTURES = json.loads((OUT/'api/report.json').read_text(encoding='utf8'))
AUDIO = OUT/'api/jobs'/FIXTURES[-1]['job']/'decoded.wav'


def screenshot(page, name):
    page.screenshot(path=OUT/f'flow-{name}.png')


def pdf(page):
    text = OUT/'text.pdf'
    outline = OUT/'outline.pdf'
    scan = OUT/'scan.pdf'
    vector_pdf(text)
    outline_pdf(outline)
    raster_pdf(text, scan, 'weak')
    page.goto(URL)
    page.click('.tabs a[href="/scores.html"]')
    page.go_back()
    expect(page.locator('#home')).to_be_visible()
    questions=Path('C:/Project/drumscribe/var/real/talkfile/시작.pdf')
    for path in (text, outline, scan, questions):
        page.goto(URL+'/scores.html')
        page.click('#pdfUpload')
        expect(page.locator('#pdfError')).to_contain_text('먼저')
        name = '가나다'*32 + '.pdf' if path == text else path.name
        page.set_input_files('#pdfFile', dict(name=name,mimeType='application/pdf',buffer=path.read_bytes()))
        expect(page.locator('#pdfFileName')).to_have_text(name)
        page.click('#pdfUpload')
        page.wait_for_selector('#pdfGrid button',timeout=120000)
        expect(page.locator('#pdfCrop')).to_be_visible()
        page.check('#pdfLabels')
        if path == text:
            expect(page.locator('.instrument-abbreviation').first).to_be_visible()
        if path == questions:
            expect(page.locator('#pdfKitSave')).to_be_visible()
        if page.locator('#pdfKitSave').count():
            choices=page.locator('#pdfQuestions select').first
            choices.select_option(index=1)
            page.click('#pdfKitSave')
            expect(page.locator('#pdfKitSave')).to_have_count(0,timeout=30000)
        expected=page.evaluate('''() => {
          for(let step=1; step<=pdfScore.bars.length; step++){
            const index=(pdfBar+step)%pdfScore.bars.length;
            if(localReviews(pdfScore.bars[index]).length) return index;
          }
          return pdfBar;
        }''')
        page.click('#pdfReviewNext')
        expect(page.locator('#pdfMeasure')).to_have_value(str(expected))
        page.click('#pdfNext')
        n=page.input_value('#pdfMeasure')
        page.reload()
        expect(page.locator('#pdfMeasure')).to_have_value(n,timeout=30000)
        screenshot(page,'pdf-'+path.stem)
        page.click('#pdfConfirm')
        page.click('#pdfPractice')
        page.wait_for_selector('.bar-targets button')
        page.click('.back-link')
        expect(page.locator('#pdfMeasure')).to_have_value(n)
def webkit_navigation(page):
    page.goto(URL+'/live.html')
    page.select_option('#liveReference',FIXTURES[2]['job'])
    for n in (2,3):
        page.tap(f'.bar-targets [data-bar="{n}"]')
    page.set_viewport_size(dict(width=852,height=340))
    expect(page.locator('#liveReference')).to_have_value(FIXTURES[2]['job'])
    assert page.evaluate('[liveMeasure.value,liveEndMeasure.value,liveLoop.checked]')==['2','3',True]
    page.tap('#rangeClear')
    page.tap('#dockToggle')
    expect(page.locator('#dockOptions')).to_be_visible()
    page.tap('#dockToggle')
    expect(page.locator('#dockOptions')).to_be_hidden()
    page.goto(URL+'/scores.html')
    rows=page.locator('#pdfList article')
    count=rows.count()
    page.once('dialog',lambda dialog:dialog.dismiss())
    rows.first.get_by_text('삭제').click()
    expect(rows).to_have_count(count)
    page.route('**/api/scores',lambda route:route.fulfill(json=[]))
    page.reload()
    expect(page.locator('#pdfList')).to_contain_text('아직')
    screenshot(page,'empty-library')


def upload(page):
    page.set_input_files('#audioFile',dict(name='연습'*45+'.wav',mimeType='audio/wav',buffer=AUDIO.read_bytes()))
    page.check('input[name=mode]')
    page.click('#submit')
    expect(page.locator('#working')).to_be_visible()
    screenshot(page,'working')
    page.wait_for_url('**/?job=*')
    page.reload()
    expect(page.locator('#print')).to_be_enabled(timeout=300000)
    expect(page.locator('#currentFile')).to_contain_text('연습')


def webkit_transcribe(page):
    page.goto(URL)
    upload(page)
    with page.expect_download() as download:
        page.click('.menu summary')
        page.click('#xmlLink')
    assert b'<score-partwise' in download.value.path().read_bytes()
    page.emulate_media(media='print')
    expect(page.locator('#score svg').first).to_be_visible()
    expect(page.locator('#player')).to_be_hidden()
    screenshot(page,'webkit-print')
    page.emulate_media(media='screen')
    page.click('#restart')
    expect(page.locator('#home')).to_be_visible()


def transcribe(page):
    page.goto(URL)
    page.click('#record')
    page.wait_for_selector('#recording:not([hidden])')
    page.wait_for_timeout(1200)
    page.click('#stop')
    expect(page.locator('#submit')).to_be_enabled()
    upload(page)
    page.click('#play')
    page.wait_for_function('!audio.paused && audio.currentTime>0')
    page.click('#speed')
    expect(page.locator('#speed')).to_contain_text('0.75')
    page.click('#play')
    page.click('.menu summary')
    with page.expect_download() as dl:
        page.click('#midiLink')
    assert dl.value.path().read_bytes().startswith(b'MThd')
    page.evaluate('window.print = () => {window.printClicked=true}')
    page.click('#print')
    assert page.evaluate('window.printClicked')
    page.emulate_media(media='print')
    expect(page.locator('#score svg').first).to_be_visible()
    expect(page.locator('#dock')).to_be_hidden()
    page.pdf(path=OUT/'print.pdf')
    page.emulate_media(media='screen')
    page.click('#restart')
    expect(page.locator('#home')).to_be_visible()
    expect(page.locator('#modeHint')).to_contain_text('드럼 소리만')
    page.reload()
    expect(page.locator('#home')).to_be_visible()


def practice(page):
    job=FIXTURES[2]['job']
    page.goto(URL+'/live.html')
    page.select_option('#liveReference',job)
    page.wait_for_selector('.bar-targets button')
    page.reload()
    page.wait_for_selector('.bar-targets button')
    page.click('#dockToggle')
    page.click('#liveListen')
    page.click('.bar-targets [data-bar="6"]')
    expect(page.locator('#seekLabel')).to_contain_text('6마디')
    page.click('#livePause')
    expect(page.locator('#livePause')).to_contain_text('계속')
    paused_at=float(page.input_value('#liveSeek'))
    page.locator('#liveSeek').focus()
    page.keyboard.press('ArrowRight')
    page.wait_for_function("t=>liveTest.context?.state==='suspended' && +liveSeek.value>t",arg=paused_at)
    page.click('#livePause')
    page.click('#liveStop')
    for bar in (2,3):
        page.click(f'.bar-targets [data-bar="{bar}"]')
    page.select_option('#rangeSpeed','80')
    page.click('#rangeListen')
    page.wait_for_function('liveTest.running')
    screenshot(page,'loop')
    page.click('#rangeClear')
    page.wait_for_function('!liveLoop.checked && +liveMeasure.value===1')
    page.click('#liveStop')
    if page.locator('#liveMic').is_hidden():
        page.click('#dockToggle')
    page.click('#liveMic')
    page.wait_for_function('liveTest.running && !!liveTest.follower',timeout=30000)
    page.wait_for_timeout(7000)
    page.click('#liveStop')
    expect(page.locator('#liveFinal')).to_be_visible(timeout=600000)
    screenshot(page,'practice-result')
    if page.locator('[data-sheet=liveSheet]').is_hidden():
        page.click('#dockToggle')
    page.click('[data-sheet=liveSheet]')
    page.click('#liveSheet .records summary')
    expect(page.locator('#liveLog')).to_contain_text('연주 점검')


def beat(page):
    page.goto(URL+'/beat.html')
    page.fill('#beatBpm','100')
    for _ in range(4):
        page.click('#beatTap')
        page.wait_for_timeout(450)
    expect(page.locator('#beatTapHint')).to_contain_text('4번')
    page.click('#beatMic')
    expect(page.locator('#beatStop')).to_be_enabled()
    page.wait_for_timeout(3500)
    page.click('#beatStop')
    expect(page.locator('#beatSummary')).to_be_visible()
    page.click('.records summary')
    expect(page.locator('#beatLog')).to_contain_text('박자 점검')
    screenshot(page,'beat-result')


def denied(page):
    page.add_init_script("""Object.defineProperty(navigator.mediaDevices,'getUserMedia',{
        value:async()=>{throw new DOMException('Permission denied','NotAllowedError')}})""")
    for path,button,error in [('/','#record','#error'),('/beat.html','#beatMic','#beatError'),
                               ('/live.html?job='+FIXTURES[2]['job'],'#liveMic','#liveError')]:
        page.goto(URL+path)
        if button=='#liveMic':
            page.click('#dockToggle')
        page.click(button)
        expect(page.locator(error)).to_contain_text('허용')
        screenshot(page,'denied-'+button[1:])


if __name__ == '__main__':
    flows = {f.__name__:f for f in (pdf,webkit_navigation,webkit_transcribe,transcribe,practice,beat,denied)}
    parser=argparse.ArgumentParser()
    parser.add_argument('flow',choices=flows)
    name=parser.parse_args().flow
    with sync_playwright() as pw:
        browser = pw.webkit.launch() if name in ('pdf','webkit_navigation','webkit_transcribe') else pw.chromium.launch(channel='chrome',args=[
            '--disable-gpu','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',
            '--use-file-for-fake-audio-capture='+str(AUDIO.resolve())])
        page=browser.new_page(viewport=dict(width=393,height=660),has_touch=True,is_mobile=True)
        errors=[]
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
        try:
            flows[name](page)
            assert not errors, errors
            print(name,'PASS')
        except Exception:
            screenshot(page,'failure-'+name)
            print(page.locator('[role=alert]:visible').all_text_contents(),errors,flush=True)
            raise
        finally:
            browser.close()
