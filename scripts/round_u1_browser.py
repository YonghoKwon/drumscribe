"""Capture the four workflows at Safari content sizes against an isolated U1 server."""
import argparse
import json
import mimetypes
import subprocess
from urllib.parse import urlsplit
from pathlib import Path

from playwright.sync_api import sync_playwright
from scripts.round_f3_browser import MEASURE, SIZES

OUT = Path("var/qa/round-u1")
URL = "http://127.0.0.1:8839"
CONTROLS = """() => {
  const small = new Set(), clipped = new Set();
  for (const el of document.querySelectorAll('a[href], button, input, select, summary, label[for]')) {
    if (el.matches('.visually-hidden') || !el.checkVisibility() ||
        el.closest('details:not([open])') && !el.matches('summary')) continue;
    const target = el.matches('input[type=checkbox]') ? el.labels[0] || el : el;
    const r = target.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const scroll = target.closest('.pdf-grid-scroll,.score-scroll');
    if (!scroll && (r.left < -0.01 || r.right > innerWidth+0.01))
      clipped.add(el.id || el.className || el.textContent.trim().slice(0,30));
    if (Math.min(r.width,r.height)<44)
      small.add(el.id || el.className || el.textContent.trim().slice(0,30));
  }
  return {small:[...small], clipped:[...clipped], overflow:document.documentElement.scrollWidth-innerWidth};
}"""


# Contrast samples use opaque text over the nearest painted backgrounds, blending
# translucent layers over the body. Native widgets and disabled controls are excluded.
CONTRAST = r"""() => {
  const lum = rgb => rgb.slice(0,3).map(n=>n/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4)
    .reduce((s,n,i)=>s+n*[.2126,.7152,.0722][i],0);
  const rgb = color => color.match(/[.\d]+/g).map(Number);
  const ratios = {};
  for (const selector of ['.wordmark','.lead','.hint','.btn.primary','.tabs [aria-current]',
                          '.needle-text','.pdf-grid th','#loopToggle','.range-speed']) {
    const el = [...document.querySelectorAll(selector)].find(e=>e.checkVisibility() && e.textContent.trim() && !e.disabled);
    if (!el) continue;
    const layers = [];
    for (let node=el;node;node=node.parentElement) layers.push(rgb(getComputedStyle(node).backgroundColor));
    const bg=layers.reverse().reduce((base,layer)=>base.map((n,i)=>n+(layer[i]-n)*(layer[3]??1)),[255,255,255]);
    const l1=lum(rgb(getComputedStyle(el).color)), l2=lum(bg);
    ratios[selector]=(Math.max(l1,l2)+.05)/(Math.min(l1,l2)+.05);
  }
  return ratios;
}"""


def transitions(page, phase, fixtures):
    """Paired evidence for state transitions that a single layout cannot show."""
    def snap(label):
        page.screenshot(path=OUT/f'{phase}-state-{label}.png')

    page.goto(URL+'/?job='+fixtures[-1]['job'])
    if phase=='after':
        page.wait_for_selector('#score svg')
    snap('restore')
    page.goto(URL+'/scores.html?score='+fixtures[2]['score'])
    page.wait_for_selector('#pdfGrid button')
    page.select_option('#pdfMeasure','5')
    page.wait_for_function('pdfBar===5')
    page.reload()
    page.wait_for_selector('#pdfGrid button')
    page.locator('#pdfMeasure').scroll_into_view_if_needed()
    snap('bar-restore')
    # The disposable library contains no user data. Exercise delete and cancel
    # against an in-memory API so the two revisions start from identical rows.
    rows=[dict(id='abcd',title='합주 연습.pdf',status='ready',confirmed=False)]
    page.route('**/api/scores',lambda route: route.fulfill(json=rows))
    def remove(route):
        rows.clear()
        route.fulfill(json={})
    page.route('**/api/scores/abcd/delete',remove)
    page.goto(URL+'/scores.html')
    page.wait_for_selector('#pdfList article')
    page.once('dialog',lambda dialog:dialog.dismiss())
    page.get_by_role('button',name='삭제').click()
    page.wait_for_function('!actionPending')
    snap('cancel-delete')
    rows.clear()
    page.reload()
    page.wait_for_function('!actionPending')
    snap('empty')
    page.unroute('**/api/scores')
    page.route('**/api/scores',lambda route:route.fulfill(json={'status_url':'/u1-queue'}))
    page.route('**/u1-queue',lambda route:route.fulfill(json={'status':'queued'}))
    page.set_input_files('#pdfFile',dict(name='합주.pdf',mimeType='application/pdf',buffer=b'%PDF-'))
    with page.expect_response('**/u1-queue'):
        page.click('#pdfUpload')
    if phase=='after':
        page.wait_for_function("pdfStatus.textContent.includes('앞선 작업')")
    snap('queue')
    logs=[dict(id='demo',date='2026-11-18T09:00:00Z',title='합주 연습',screen='beat',
               start_bar=1,end_bar=2,target_bpm=120,ok_ratio=1,mean_ms=0,tempo_start=120,tempo_end=120)]
    page.route('**/api/practice-log',lambda route:route.fulfill(json=logs))
    def remove_log(route):
        logs.clear()
        route.fulfill(json={})
    page.route('**/api/practice-log/demo',remove_log)
    page.goto(URL+'/beat.html')
    page.click('.records summary')
    page.once('dialog',lambda dialog:dialog.dismiss())
    page.click('#beatLog button')
    if phase=='before':
        page.wait_for_selector('#beatLog button',state='detached')
    snap('cancel-record-delete')
    page.goto(URL+'/live.html?job='+fixtures[2]['job'])
    page.wait_for_selector('.bar-targets button')
    if page.locator('#dockOptions').is_hidden():
        page.tap('#dockToggle')
    page.tap('[data-sheet=liveSheet]')
    hint=page.get_by_text('악보에서 시작 마디',exact=False)
    hint.scroll_into_view_if_needed()
    snap('loop-help')


def baseline_files(phase):
    baseline = {}
    if phase == 'before':
        for path in Path('frontend').iterdir():
            if path.suffix in ('.html','.js','.mjs','.css'):
                baseline[path.name] = subprocess.check_output(['git','show','19768e9:'+path.as_posix()])
    return baseline


def use_baseline(page,baseline):
    if baseline:
        def serve(route):
            name = urlsplit(route.request.url).path.lstrip('/') or 'index.html'
            if name in baseline:
                mime = 'text/javascript' if name.endswith(('.js','.mjs')) else mimetypes.guess_type(name)[0]
                route.fulfill(body=baseline[name], content_type=mime+'; charset=utf-8')
            else:
                route.continue_()
        page.route('**/*',serve)


def matrix(browser, phase):
    fixtures = json.loads((OUT/'api/report.json').read_text(encoding='utf8'))
    rows = []
    baseline = baseline_files(phase)
    for width, height in SIZES:
        for theme in ('light', 'dark'):
            page = browser.new_page(viewport=dict(width=width,height=height), color_scheme=theme,
                                    is_mobile=True, has_touch=True)
            use_baseline(page,baseline)
            errors, console = [], []
            page.on('pageerror', lambda err: errors.append(str(err)))
            page.on('console', lambda msg: console.append(msg.text) if msg.type=='error' else None)

            def capture(name):
                page.evaluate("""() => Promise.all([...document.querySelectorAll('dialog[open]')]
                    .flatMap(dialog=>dialog.getAnimations()).map(animation=>animation.finished))""")
                page.screenshot(path=OUT/f'{phase}-{width}-{theme}-{name}.png')
                metrics = page.evaluate(CONTROLS)
                metrics["contrast"] = page.evaluate(CONTRAST)
                if name == 'first-result':
                    metrics['visibleNoteheads'] = page.evaluate("""() => {
                      const top = document.querySelector('.appbar').getBoundingClientRect().bottom;
                      const bottom = document.querySelector('#player').getBoundingClientRect().top;
                      return [...document.querySelectorAll('#score .vf-notehead')].filter(el=>{
                        const r=el.getBoundingClientRect();
                        return r.width>0 && r.height>0 && r.top>=top && r.bottom<=bottom &&
                               r.left>=0 && r.right<=innerWidth;
                      }).length;
                    }""")
                if name in ('live','loop','expanded'):
                    metrics['overlap'] = page.evaluate(MEASURE)['overlap']
                if name in ('home','first-result','result','tools','library','editor','beat'):
                    metrics['overlap'] = page.evaluate("""name => {
                      const main=document.querySelector('main'), clip=main.getBoundingClientRect();
                      const selectors={home:'.uploader','first-result':'.score-scroll',result:'.score-scroll',
                                       tools:'#toolbar',library:'#pdfList',editor:'.pdf-grid-scroll',beat:'#beatStrip'};
                      const content=document.querySelector(selectors[name]).getBoundingClientRect();
                      const c=getComputedStyle(main).overflowY==='auto'?clip:{top:0,bottom:innerHeight};
                      const ids=['.appbar','.tabs'];
                      if (['first-result','result','tools'].includes(name)) ids.push('#player');
                      if (name==='beat') ids.push('#beatControls','.stage');
                      return ids.reduce((sum,id)=>{
                        const b=document.querySelector(id).getBoundingClientRect();
                        return sum+Math.max(0,Math.min(content.right,b.right,innerWidth)-Math.max(content.left,b.left,0))*
                          Math.max(0,Math.min(content.bottom,b.bottom,innerHeight,c.bottom)-Math.max(content.top,b.top,0,c.top));
                      },0);
                    }""",name)
                rows.append(dict(size=[width,height], theme=theme, screen=name,
                                 errors=errors[:],console=console[:],**metrics))
                errors.clear()
                console.clear()

            page.goto(URL)
            capture('home')
            # Exercise the result renderer with a completed, isolated backend job.
            page.evaluate("""id => {
                chooseFile(new File([], 'long.wav'), '합주연습'.repeat(25)+'.wav');
                currentJob=id;
                return poll(id);
            }""", fixtures[-1]['job'])
            capture('first-result')
            if phase=='after':
                page.click('#legendToggle')
                assert page.locator('#legend').is_visible()
                page.click('#legendToggle')
                assert page.locator('#legend').is_hidden()
            page.locator('#score').scroll_into_view_if_needed()
            capture('result')
            page.locator('#gridForm').scroll_into_view_if_needed()
            capture('tools')
            page.goto(URL+'/scores.html')
            capture('library')
            # Use an actual browser import in the workflow test. This matrix opens
            # the same persisted score on every viewport without changing it.
            page.goto(URL+'/scores.html?score='+fixtures[2]['score'])
            page.wait_for_selector('#pdfGrid button')
            page.locator('#pdfGrid').scroll_into_view_if_needed()
            capture('editor')
            page.goto(URL+'/beat.html')
            page.locator('#beatStrip').scroll_into_view_if_needed()
            capture('beat')
            page.click('[data-sheet=beatSheet]')
            capture('settings')
            page.goto(URL+'/live.html?job='+fixtures[2]['job'])
            page.wait_for_selector('.bar-targets button')
            capture('live')
            for bar in (2,3):
                page.tap(f'.bar-targets [data-bar="{bar}"]')
            capture('loop')
            page.tap('#dockToggle')
            capture('expanded')
            page.tap('[data-sheet=liveSheet]')
            capture('live-settings')
            if width==393 and theme=='light':
                transitions(page,phase,fixtures)
            page.context.close()
            (OUT/f'{phase}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')


def safe_area(browser,phase):
    page=browser.new_page(viewport=dict(width=852,height=340),is_mobile=True,has_touch=True)
    use_baseline(page,baseline_files(phase))
    cdp=page.context.new_cdp_session(page)
    cdp.send('Emulation.setSafeAreaInsetsOverride',{'insets':dict(left=59,right=59,bottom=21,top=0)})
    page.goto(URL+'/beat.html')
    values=page.evaluate("""() => {
      const box=id=>document.querySelector(id).getBoundingClientRect();
      return {gridLeft:box('#beatStrip').left,gridRight:innerWidth-box('#beatStrip').right,
              dockLeft:box('#beatControls').left,dockBottom:innerHeight-box('#beatControls').bottom};
    }""")
    page.screenshot(path=OUT/f'{phase}-state-safe-area.png')
    (OUT/f'{phase}-safe-area.json').write_text(json.dumps(values,indent=2),encoding='utf8')
    if phase=='after':
        assert min(values['gridLeft'],values['gridRight'],values['dockLeft'])>=59 and values['dockBottom']>=21, values
    page.add_init_script("""Object.defineProperty(navigator.mediaDevices,'getUserMedia',{
        value: async()=>{throw new DOMException('Permission denied','NotAllowedError')}})""")
    page.reload()
    page.click('#beatMic')
    page.wait_for_selector('#beatError:not([hidden])')
    page.screenshot(path=OUT/f'{phase}-state-permission.png')
    fixtures=json.loads((OUT/'api/report.json').read_text(encoding='utf8'))
    page.goto(URL+'/live.html?job='+fixtures[2]['job'])
    page.click('#dockToggle')
    page.set_input_files('#liveFile',OUT/'api/jobs'/fixtures[-1]['job']/'decoded.wav')
    page.route('**/practice',lambda route:route.fulfill(json={'status_url':'/u1-pending'}))
    page.route('**/u1-pending',lambda route:route.fulfill(json={'status':'running'}))
    page.click('#livePlay')
    page.wait_for_function('liveTest.running')
    with page.expect_request('**/u1-pending'):
        page.click('#liveStop')
    page.screenshot(path=OUT/f'{phase}-state-detail.png')
    # Hold the browser audio resume promise to inspect the otherwise brief startup.
    page.add_init_script("""AudioContext.prototype.resume = () => new Promise(()=>{})""")
    page.goto(URL+'/live.html?job='+fixtures[2]['job'])
    page.wait_for_selector('.bar-targets button')
    if page.locator('#dockOptions').is_hidden():
        page.click('#dockToggle')
    page.click('#liveListen')
    page.wait_for_function('liveListen.disabled')
    page.screenshot(path=OUT/f'{phase}-state-audio-start.png')
    if phase=='after':
        assert page.locator('.bar-targets button').first.is_disabled()
    page.context.close()
    page=browser.new_page(viewport=dict(width=820,height=1100),has_touch=True,is_mobile=True)
    use_baseline(page,baseline_files(phase))
    page.goto(URL+'/live.html?job='+fixtures[2]['job'])
    page.click('#dockToggle')
    page.click('#liveListen')
    page.wait_for_function('liveTest.running')
    page.click('.bar-targets [data-bar="6"]')
    page.wait_for_function("seekLabel.textContent.includes('6마디')")
    page.click('#livePause')
    page.wait_for_function("liveTest.context.state==='suspended'")
    page.wait_for_timeout(250)
    initial=float(page.input_value('#liveSeek'))
    page.evaluate('window.pausedContext=liveTest.context')
    page.locator('#liveSeek').press('ArrowRight')
    page.wait_for_function("liveTest.context!==pausedContext && liveTest.context?.state==='suspended'")
    page.wait_for_timeout(250)
    value=float(page.input_value('#liveSeek'))
    (OUT/f'{phase}-paused-seek.json').write_text(json.dumps(dict(initial=initial,after=value)),encoding='utf8')
    page.screenshot(path=OUT/f'{phase}-state-paused-seek.png')
    if phase=='after':
        assert round(value-initial,2)==0.01
    page.context.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('phase',choices=['before','after'])
    args = parser.parse_args()
    with sync_playwright() as pw:
        matrix(pw.webkit.launch(),args.phase)
        safe_area(pw.chromium.launch(channel='chrome',args=['--disable-gpu']),args.phase)
    if args.phase == 'after':
        results=json.loads((OUT/'after.json').read_text(encoding='utf8'))
        assert len(results)==len(SIZES)*2*12
        assert all(r['visibleNoteheads']>0 for r in results if r['screen']=='first-result')
        assert min(v for r in results for v in r['contrast'].values())>=4.5, 'Text contrast below 4.5'
        assert all(not any(r.get(k) for k in ('small','clipped','overflow','overlap','errors','console')) for r in results), 'See after.json'
