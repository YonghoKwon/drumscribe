"""Measure whether the listening bar points at the beat of each scheduled drum sound.

Run against a server on 127.0.0.1:8000 with Playwright and local Chrome:
    python scripts/listen_sync_probe.py <score title fragment>
Median difference should be 0 (16th-note units).
"""
from playwright.sync_api import sync_playwright
import bisect,sys
song=sys.argv[1] if len(sys.argv)>1 else '시작'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',args=['--autoplay-policy=no-user-gesture-required'])
    pg=b.new_page(viewport={'width':393,'height':660});errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8000/live.html');pg.wait_for_timeout(2000)
    opts=pg.evaluate("[...document.querySelectorAll('#liveReference option')].map(o=>[o.value,o.textContent])")
    sel=[o for o in opts if song in o[1]][0]
    pg.select_option('#liveReference',sel[0]);pg.wait_for_timeout(3000)
    pg.evaluate("document.getElementById('liveListen').click()");pg.wait_for_timeout(10000)
    t=pg.evaluate("({notes:window.liveTelemetry.scoreNotes,cur:window.liveTelemetry.cursorSamples})")
    bpm=pg.evaluate("document.getElementById('liveBpm').textContent")
    print('errors',errs,'notes',len(t['notes']),'samples',len(t['cur']),'bpm',bpm)
    cur=t['cur'];times=[c['ctxTime'] for c in cur];diffs=[]
    for n in t['notes']:
        i=bisect.bisect_left(times,n['time'])
        if 0<i<len(cur):
            a,c=cur[i-1],cur[i]
            if c['ctxTime']-a['ctxTime']>0.1: continue
            f=(n['time']-a['ctxTime'])/(c['ctxTime']-a['ctxTime']);diffs.append(a['tick']+f*(c['tick']-a['tick'])-n['tick'])
    diffs.sort();print('n',len(diffs),'median diff (16th notes)',round(diffs[len(diffs)//2],3) if diffs else None,'range',[round(diffs[0],3),round(diffs[-1],3)] if diffs else None)
    print('shown-ctx lag ms',round((cur[-1]['ctxTime']-cur[-1]['shown'])*1000,1) if cur else None)
    b.close()
