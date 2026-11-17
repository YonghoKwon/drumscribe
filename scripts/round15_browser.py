"""393px acceptance using an isolated API, Chrome CDP and the regular score editor."""
from collections import Counter
from itertools import repeat
from pathlib import Path
import os
import socket
import subprocess
import sys
import time

import httpx
from scripts import round14_browser as harness
from scripts.round15_measure import FILES, SOURCE, OUT
from scripts.round14_common import write,load

OUT=Path(os.environ.get('ROUND15_BROWSER_INPUT', OUT))
DEST=OUT/'browser-final'


def run_song(browser,key,name):
    b=browser
    b.command('Page.navigate',dict(url=harness.URL+'/scores.html'))
    b.wait("typeof action==='function'&&!actionPending")
    b.upload('#pdfFile',(SOURCE/name).resolve())
    b.js("document.getElementById('pdfForm').requestSubmit();true")
    b.wait("!!pdfId&&!!pdfScore&&document.querySelector('#pdfKitSave')!==null&&!actionPending",120)
    score_id=b.js('pdfId')
    clean=httpx.get(f'{harness.URL}/api/scores/{score_id}/score').json()['score']
    assert clean==load(OUT/f'{key}.json')
    assert b.js("document.documentElement.scrollWidth<=393&&document.querySelectorAll('.pdf-kit canvas').length===3")
    b.screen(f'{key}-kit-393.png')
    b.js("document.getElementById('pdfKitSave').click();true")
    b.wait("pdfScore.questions.every(q=>q.answer===q.default)&&!actionPending")
    samples={'geudae':[17,41,46,70],'saranghagin':[4,8,28,60],'sijak':[22,54,69,86]}[key]
    for sample in samples:
        index=next(i for i,bar in enumerate(clean['bars']) if bar['source_measure']==sample)
        b.js(f"document.getElementById('pdfMeasure').value={index};document.getElementById('pdfMeasure').dispatchEvent(new Event('change'));true")
        b.wait(f"pdfBar==={index}&&!actionPending&&!!document.querySelector('#pdfNotation svg[viewBox]')")
        b.js("document.getElementById('pdfLabels').click();true")
        bar=clean['bars'][index]
        heads=[*bar['hits'], *bar.get('tie_continuations',[])]
        abbreviations=dict(closed_hat='HH', open_hat='OH', pedal_hat='PH', snare='S', kick='K',
                           side_stick='SS', high_tom='T1', mid_tom='T2', floor_tom='FT',
                           crash='CR', ride='RD', ride_bell='RB', china='CH', splash='SP')
        wanted=Counter(label for head in heads for label in repeat(abbreviations[head['instrument']], 1+len(head.get('graces',[]))))
        labels=b.js("[...document.querySelectorAll('.instrument-abbreviation')].map(n=>n.textContent)")
        assert Counter(labels)==wanted, (key,sample,labels,wanted)
        # The two panel crops are recorded independently so fixed mobile navigation
        # never occludes a note when the screenshot spans more than one viewport.
        import base64
        for selector,label in [('#pdfCrop','source'),('#pdfNotation svg','reading')]:
            box=b.js(f"""(()=>{{const e=document.querySelector('{selector}');e.scrollIntoView({{block:'center'}});
                const r=e.getBoundingClientRect();return {{x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height,scale:1}}}})()""")
            capture=b.command('Page.captureScreenshot',dict(format='png',clip=box,captureBeyondViewport=True))
            (DEST/f'{key}-{sample}-{label}.png').write_bytes(base64.b64decode(capture['data']))
        b.js("document.getElementById('pdfLabels').click();true")
        assert b.js("document.querySelectorAll('.instrument-abbreviation').length===0")
    b.js("document.getElementById('pdfConfirm').click();true")
    b.wait('pdfState.confirmed&&!actionPending')
    b.js('window.previousKitDocument=true;true')
    b.command('Page.reload')
    b.wait("!window.previousKitDocument&&typeof pdfScore!=='undefined'&&!!pdfScore&&pdfState.confirmed&&pdfScore.questions.every(q=>q.answer===q.default)&&!actionPending")
    jid=b.js('pdfState.practice_job_id')
    assert any(r['id']==jid and r['kind']=='PDF 악보' for r in httpx.get(harness.URL+'/api/practice-scores').json())
    b.command('Page.navigate',dict(url=harness.URL+'/live.html?job='+jid))
    b.wait("!!window.liveTest&&!document.getElementById('liveControls').hidden",120)
    return dict(flow=True,samples=samples,score_id=score_id,practice_id=jid)


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    harness.DEST=harness.browser_lib.OUT=DEST
    harness.browser_lib.BASE=harness.URL
    def free(port):
        with socket.socket() as sock:return sock.connect_ex(('127.0.0.1',port))!=0
    ports=(8850,8851)
    assert all(free(p) for p in ports)
    env={**os.environ,'CUDA_VISIBLE_DEVICES':'-1','HF_HUB_OFFLINE':'1','PYTHONUTF8':'1','DRUMSCRIBE_TRANSCRIBER':'original'}
    rows={}
    with (DEST/'server.log').open('wb') as log:
        server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8850','--job-root',str((DEST/'api').resolve())],
            env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        browser=None
        try:
            for _ in range(200):
                if server.poll() is not None:raise RuntimeError('server exited')
                try:
                    if httpx.get(harness.URL+'/health').is_success:break
                except httpx.HTTPError:pass
                time.sleep(.1)
            browser=harness.Browser()
            for key,name in FILES.items():
                rows[key]=run_song(browser,key,name)
                write(DEST/'results.json',rows)
            rows['exceptions']=browser.exceptions
        finally:
            try:
                if browser:browser.close()
            finally:
                server.terminate();server.wait(timeout=30)
                rows['ports_closed']={str(p):free(p) for p in ports}
                write(DEST/'results.json',rows)


if __name__=='__main__':main()
