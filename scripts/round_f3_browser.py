"""Measure practice at Safari content viewport sizes using Playwright WebKit."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
import wave

from playwright.sync_api import sync_playwright

OUT = Path('var/qa/round-f3').resolve()
URL = 'http://127.0.0.1:8842'
SIZES = [(393, 660), (852, 340), (820, 1100), (1180, 740)]

MEASURE = """() => {
  const rect = el => el.getBoundingClientRect();
  const pane = document.querySelector('.score-scroll'), score = rect(pane);
  const stage = rect(document.querySelector('.stage')), dock = rect(liveControls);
  const area = (a,b) => Math.max(0,Math.min(a.right,b.right)-Math.max(a.left,b.left)) *
                        Math.max(0,Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top));
  const view = {left:0, top:0, right:innerWidth, bottom:innerHeight};
  const overlap = area(score,stage)+area(score,dock);
  const excluded = [stage,dock];
  const bars = [...document.querySelectorAll('.bar-targets button')].filter(el => {
    const r = rect(el);
    return [score, view].every(b => r.left >= b.left && r.right <= b.right+.5 &&
      r.top >= b.top && r.bottom <= b.bottom) && excluded.every(b => !area(r,b));
  });
  const controls = [...document.querySelectorAll('a,button,input,select,label[for]')]
    .filter(el=>!el.matches('.visually-hidden') && rect(el).width && rect(el).height);
  return {percent:100*(area(score,view)-overlap)/innerWidth/innerHeight, overlap,
    stage:stage.height, dock:dock.height, bars:bars.map(el=>Number(el.dataset.bar)),
    rows:bars.map(el=>Math.round(rect(el).top)), overflow:document.documentElement.scrollWidth-innerWidth,
    scoreOverflow:pane.scrollWidth-pane.clientWidth,
    small:controls.filter(el=>Math.min(rect(el).width,rect(el).height)<43.99).map(el=>el.id||el.textContent)};
}"""


@contextmanager
def server(python):
    with socket.socket() as sock:
        assert sock.connect_ex(('127.0.0.1', 8842)) != 0
    with (OUT/'server.log').open('ab') as log:
        proc = subprocess.Popen([python, 'scripts/isolated_server.py', '--port', '8842',
                                 '--job-root', str(OUT/'api')], stdout=log, stderr=log,
                                env={**os.environ, 'CUDA_VISIBLE_DEVICES':'-1', 'PYTHONPATH':''})
        try:
            for _ in range(200):
                try:
                    with urlopen(URL+'/health', timeout=1):
                        break
                except OSError:
                    if proc.poll() is not None:
                        raise RuntimeError('server exited')
                    time.sleep(.1)
            else:
                raise TimeoutError('server startup')
            yield
        finally:
            proc.terminate()
            proc.wait(30)


def measure(browser, phase, job, width, height, sample):
    page = browser.new_page(viewport=dict(width=width,height=height), is_mobile=True, has_touch=True)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    if phase == 'before':
        for name, mime in [('live.html','text/html'),('live.js','text/javascript'),('live.css','text/css')]:
            body = subprocess.check_output(['git','show','0c38e6f:frontend/'+name])
            page.route('**/'+name+'*', lambda route, request, body=body, mime=mime:
                       route.fulfill(body=body,content_type=mime+'; charset=utf-8'))
    page.goto(URL+'/live.html?job='+job)
    page.wait_for_selector('#liveMarks',state='attached')
    if phase == 'ready':
        row = {'size':[width,height], 'ready':page.evaluate(MEASURE),
               'audioContext':page.evaluate('typeof AudioContext')}
        for expanded in (True, False):
            page.tap('#dockToggle')
            page.reload()
            page.wait_for_selector('#liveMarks',state='attached')
            assert page.locator('#dockOptions').is_visible() == expanded
        row['toggleAndPersist'] = True
        row['exceptions'] = errors
        assert not errors
        page.context.close()
        return row
    page.evaluate('liveLead.value=0')
    after = phase == 'after'
    if after:
        assert page.locator('#dockOptions').is_hidden()
        page.tap('#quickPlay')
    else:
        page.tap('#liveListen')
    page.wait_for_function("!liveError.hidden || (window.liveTest?.running && document.querySelector('.live-reference'))")
    assert page.locator("#liveError").is_hidden(), page.locator("#liveError").inner_text()
    row = {'size':[width,height], 'listen':page.evaluate(MEASURE)}
    page.evaluate("""() => {
        const plan=liveTest.plan;
        const beat=plan.segments.find(s=>plan.now(s.time+.01).measure===30);
        liveSeek.value=beat.time-plan.startTime+.25;
        liveSeek.dispatchEvent(new Event('change'));
    }""")
    page.wait_for_function("liveTest.running && liveCountBar.textContent==='30마디'")
    row['bar30'] = page.evaluate(MEASURE)
    if after:
        assert 30 in row['bar30']['bars'], row
    page.screenshot(path=OUT/f'{phase}-{width}x{height}.png')
    if after:
        assert page.evaluate('!liveTest.follower && !liveTelemetry.paintEvents.length && !liveTelemetry.onsets.length')
        for expanded in (True, False, True):
            page.tap('#dockToggle')
            assert page.locator('#dockOptions').is_visible() == expanded
            assert page.get_attribute('#dockToggle','aria-expanded') == str(expanded).lower()
            if expanded:
                row['expanded'] = page.evaluate(MEASURE)
        page.reload()
        page.wait_for_selector('#liveMarks',state='attached')
        assert page.locator('#dockOptions').is_visible()
        page.set_input_files('#liveFile',sample)
        page.evaluate('liveDetailed.checked=false;liveLead.value=0')
        page.tap('#livePlay')
        page.wait_for_function('liveTest.running && !!liveTest.follower')
        page.tap('#dockToggle')
        row['file'] = page.evaluate(MEASURE)
        page.tap('#liveStop')
        page.reload()
        page.wait_for_selector('#liveMarks',state='attached')
        assert page.locator('#dockOptions').is_hidden()
        row['toggleAndPersist'] = True
    row['exceptions'] = errors
    page.context.close()
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['before','after','ready'])
    parser.add_argument('--server-python', default=sys.executable)
    parser.add_argument('--chrome', action='store_true')
    args = parser.parse_args()
    jobs = json.loads((OUT/'api/report.json').read_text(encoding='utf8'))
    job = next(r['job'] for r in jobs if r['title']=='그대만 있다면.pdf')
    sample = OUT/'practice.wav'
    with wave.open(str(sample),'wb') as wav:
        wav.setparams((1,2,44100,0,'NONE','NONE'))
        wav.writeframes(bytes(44100*2*25))
    with server(args.server_python), sync_playwright() as pw:
        browser = (pw.chromium.launch(channel='chrome',args=['--disable-gpu']) if args.chrome
                   else pw.webkit.launch())
        rows = []
        for w,h in SIZES:
            row = measure(browser,args.phase,job,w,h,sample)
            rows.append(row)
            print(w,h,row,flush=True)
            (OUT/f'{args.phase}.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
        browser.close()
    if args.phase=='after':
        for row in rows:
            w,h = row['size']
            for mode in ['listen','file','expanded','bar30']:
                r = row[mode]
                assert r['percent'] >= {(393,660):65,(852,340):60}.get((w,h),75)
                assert r['overlap']==0 and r['stage']<=56 and (mode=='expanded' or r['dock']<=64)
                assert len(r['bars']) >= {(393,660):4,(852,340):4,(1180,740):8}.get((w,h),0)
            for mode in ['listen','file','expanded','bar30']:
                assert not row[mode]['small'] and row[mode]['overflow']==0 and row[mode]['scoreOverflow']==0
            assert not row['exceptions']


if __name__ == '__main__':
    main()
