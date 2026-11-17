"""Per-level PDF UI acceptance on a real server. Confirmation needs E barrier."""
from pathlib import Path
import argparse,json,os,subprocess,sys,time
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts import round06_browser_smoke as browser_lib
from scripts.round07_pdf_eval import BASE as PDF_BASE,PATTERNS,DEVELOPMENT,evaluate,write,SOURCE
from scripts.round07_live_prepare import stem,read
from scripts.round07_browser_smoke import Headless

OUT=runtime.VAR/'qa/round07/acceptance';BASE='http://127.0.0.1:8767'


def run(pairs,live=False):
    OUT.mkdir(parents=True,exist_ok=True);log=(OUT/'server.log').open('ab')
    server=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port','8767','--job-root',str(OUT/'api')],stdout=log,stderr=subprocess.STDOUT,
        env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original','HF_HUB_OFFLINE':'1'},creationflags=subprocess.CREATE_NO_WINDOW)
    browser=None;rows=[]
    try:
        for _ in range(200):
            if server.poll() is not None:raise RuntimeError('Isolated server failed; no existing process stopped')
            try:
                if httpx.get(BASE+'/health').status_code==200:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        browser_lib.OUT=OUT;browser_lib.BASE=BASE;browser=Headless()
        for song,level in pairs:
            path=next(PDF_BASE.glob(PATTERNS[song].format(level=level)));browser.command('Page.navigate',dict(url=BASE+'/scores.html'))
            browser.wait("!!document.getElementById('pdfFile') && typeof action==='function' && !actionPending",30)
            browser.upload('#pdfFile',path);browser.js("document.getElementById('pdfForm').requestSubmit();true")
            browser.wait("!!pdfId && !!pdfScore && !!document.querySelector('#pdfNotation svg') && !document.getElementById('pdfSave').disabled",120)
            sid=browser.js('pdfId');before=httpx.get(BASE+f'/api/scores/{sid}/score').json()['score']
            # Reversible toggle at a real inspected bar, then restore revision 1.
            browser.js("document.querySelector('#pdfGrid button').click();document.getElementById('pdfSave').click();true")
            browser.wait("pdfState.revision===2 && !pdfDirty && !document.getElementById('pdfUndo').disabled",60)
            browser.js("document.getElementById('pdfUndo').click();true");browser.wait("pdfState.revision===3 && !document.getElementById('pdfConfirm').disabled",60)
            restored=httpx.get(BASE+f'/api/scores/{sid}/score').json()['score'];assert restored==before
            browser.js("document.getElementById('pdfConfirm').click();true");browser.wait("pdfState.confirmed && !document.getElementById('pdfConfirm').disabled",60)
            jid=browser.js('pdfState.practice_job_id')
            metrics=evaluate(song,level,imported=before)
            metrics.update(P4=True,score_id=sid,job_id=jid,acceptance='headless upload, same-bar PDF/OSMD, grid toggle/save, exact restore, confirm, practice reference')
            rows.append(metrics);write(OUT/song/f'lv{level}-pdf.json',metrics)
            print('P4',song,level,'PASS',flush=True)
            if live and (song,level)==('cheongrok',1):
                browser.command('Page.navigate',dict(url=BASE+f'/live.html?job={jid}'))
                browser.wait("!!window.liveTest && !document.getElementById('liveControls').hidden",60)
                clock=read(SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json')['first_downbeat_seconds']
                audio=stem(song,level);browser.upload('#liveFile',audio)
                # The first bar is a full written rest. Start at bar 2 and skip
                # exactly that fixed score-clock duration, no detector refit.
                offset=clock+240/before['bpm']
                browser.js(f"document.getElementById('liveMeasure').value='2';document.getElementById('liveOffset').value={offset};document.getElementById('livePlay').click();true")
                browser.wait('window.liveTest.running',30);browser.wait('window.liveTelemetry.paintEvents.length>=12',60)
                browser.screen('real-live.png')
                browser.wait("!!window.liveTelemetry.precise || !document.getElementById('liveError').hidden",600)
                telemetry=browser.js('window.liveTelemetry');error=browser.js("document.getElementById('liveError').hidden?'':document.getElementById('liveError').textContent")
                integration=dict(song=song,level=level,job_id=jid,score_id=sid,source=str(audio),source_offset=offset,source_start_measure=2,
                    live_marks=len(telemetry['paintEvents']),precise=telemetry.get('precise'),error=error,I2=bool(telemetry.get('precise')),
                    method='actual PDF upload/edit/restore/confirm, full separated WAV at real speed through AudioWorklet, automatic actual-model practice upload')
                write(OUT/'integration.json',integration);browser.screen('real-final.png');print('I2',json.dumps(integration,ensure_ascii=False),flush=True)
        assert not browser.exceptions,browser.exceptions
    finally:
        if browser:browser.close()
        server.terminate();server.wait(timeout=40);log.close()
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--development',action='store_true');p.add_argument('--missing',action='store_true');p.add_argument('--live',action='store_true');a=p.parse_args()
    if not a.development and not a.missing:p.error('Confirmation is only allowed through frozen round07_final runner')
    pairs=DEVELOPMENT if a.development else [('shutdown',3),('cheongrok',3)]
    write(OUT/('development.json' if a.development else 'missing.json'),run(pairs,a.live))
