"""Exclusive one-shot campaign. Never retry or reselect after opening data."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import os
import subprocess
import time
import traceback
import socket
import httpx
from scripts.round08_common import *

FREEZE=ROOT/'docs/ai/results/ROUND-08-freeze.json'

def code_files():
    measurement=['round08_common.py','round08_pdf.py','round08_live.py','round08_live_eval.mjs',
                 'round08_reference.py','round08_browser.py','round08_confirmation.py']
    return sorted({*ROOT.glob('backend/app/scores/*.py'),*ROOT.glob('frontend/live*'),*ROOT.glob('frontend/scores*'),
                   *(ROOT/'scripts'/name for name in measurement),*ROOT.glob('backend/app/pipeline/*.py'),
                   ROOT/'backend/app/practice/compare.py',ROOT/'evaluation/real.py',ROOT/'docs/runtime-config.json',ROOT/'docs/model-lock.json'})

def freeze():
    paths=[str(p.relative_to(ROOT)).replace('\\','/') for p in code_files() if p.is_file()]
    assert not subprocess.check_output(['git','diff','HEAD','--',*paths],text=True).strip(),'Commit code before freeze'
    for path in paths:subprocess.run(['git','ls-files','--error-unmatch',path],check=True,capture_output=True)
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    value=dict(code_commit=commit,files={p:digest(ROOT/p) for p in paths},
               method='hmm',sample_rates=[44100,48000],synthetic_A=[8081,8082,8083],synthetic_B=[808101,808102,808103],
               confirmation='one campaign, automatic PDF gate, fixed ride reply alternative; full browser stream 44100 + Node stream 48000; B full and two-bar-skip stress',
               contamination='hama Lv3 measure148 from old ROUND-07 import was accidentally exposed before freeze; hama is NOT independent confirmation',
               thresholds=dict(P2=.98,P3=.99,L1_p95_ms=250,L2_recall=.90,L2_precision=.85,L3_accuracy=.95,L3_resync_bars=2,L3_bpm_error=2,L4=.85),
               at=datetime.now(timezone.utc).isoformat())
    write(FREEZE,value);return value

def barrier():
    frozen=read(FREEZE)
    for path,sha in frozen['files'].items():assert digest(ROOT/path)==sha,'Frozen source changed: '+path
    assert subprocess.run(['git','merge-base','--is-ancestor',frozen['code_commit'],'HEAD'],capture_output=True).returncode==0
    assert DONE.is_file(),'PREP not complete'
    return frozen

def verify_prep():
    data=read(DONE);entries=[]
    def visit(item):
        if isinstance(item,list):
            for v in item:visit(v)
        elif isinstance(item,dict):
            if 'sha256' in item and any(k in item for k in ('path','file','relative_path')):
                entries.append((item.get('path',item.get('file',item.get('relative_path'))),item['sha256']))
            for k,v in item.items():
                if isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v.lower()) and ('/' in k or '.' in k):entries.append((k,v))
                elif isinstance(v,(dict,list)):visit(v)
    visit(data)
    assert entries,'PREP completion manifest has no recognizable file hashes'
    checked=[]
    for name,sha in entries:
        path=Path(name)
        if not path.is_absolute():path=SOURCE/path
        path=path.resolve();assert path.is_relative_to(SOURCE.resolve()),'PREP manifest path outside var/real'
        assert digest(path)==sha,str(path)
        checked.append(dict(path=str(path.relative_to(SOURCE)),sha256=sha))
    return dict(done_sha256=digest(DONE),checked=checked)

def wait_gpu():
    from scripts.round08_browser import active_gpu_jobs
    started=time.monotonic()
    while active_gpu_jobs():
        if time.monotonic()-started>3*3600:raise RuntimeError('User GPU queue remained active; no overlap permitted')
        time.sleep(30)

def prepare(song,level):
    """Read new PREP files only inside the charged confirmation campaign."""
    confirmation_guard(song=song)
    from backend.app.pipeline.separate import separate
    from backend.app.pipeline.transcribe import transcribe,inference_signature
    dest=OUT/'confirmation-inputs'/song/f'lv{level}';dest.mkdir(parents=True,exist_ok=True)
    source=SOURCE/song/f'lv{level}.wav';assert source.is_file(),str(source)
    overlay=SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json'
    if not overlay.exists():overlay=SOURCE/song/f'lv{level}.reference.json'
    ref=read(overlay);assert isinstance(ref.get('first_downbeat_seconds'),(int,float)),'PREP acoustic clock missing'
    clock_path=SOURCE/song/f'lv{level}.clock.json'
    if clock_path.exists():
        clock=read(clock_path)
        assert isinstance(clock.get('new_first_downbeat'),(int,float)),'PREP acoustic clock field missing'
        if ref['first_downbeat_seconds']!=clock['new_first_downbeat']:
            adjusted=deepcopy(ref);adjusted['first_downbeat_seconds']=clock['new_first_downbeat']
            overlay=dest/'reference-overlay.json';write(overlay,adjusted)
    wait_gpu();audio=separate(source,dest/'separated')
    wait_gpu();os.environ['DRUMSCRIBE_TRANSCRIBER']='original';raw=transcribe(audio)
    precise=dest/'current-precise-raw.json';write(precise,dict(identity=dict(audio_sha256=digest(audio),inference=inference_signature()),raw=raw))
    meta=dict(stem=str(audio),reference_overlay=str(overlay),precise_cache=str(precise),
              clock_basis='PREP frozen acoustic first_downbeat_seconds',source_sha256=digest(source),reference_sha256=digest(overlay))
    write(dest/'meta.json',meta);return meta

def browser_metrics(song,level,score,telemetry,meta):
    from scripts.round08_live import coalesce,match_times
    from scripts.round08_reference import union_times,selected_time
    from backend.app.scores.importer import events as score_events
    from backend.app.practice.compare import compare
    ref=read(meta['reference_overlay']);first=ref['first_downbeat_seconds'];tick=15/ref['bpm'];selected=set(ref['selected_measures'])
    offset=max(0,first);epoch=telemetry['audioStarted']
    onsets=[{**e,'time':e['time']-epoch+offset} for e in telemetry['onsets']]
    predicted=coalesce(e['time'] for e in onsets if selected_time(ref,e['time']))
    detection=match_times(union_times(ref),predicted)
    precise=compare(score_events(score),score['bpm'],read(meta['precise_cache'])['raw']['events'])
    notes=[{**n,'played_time':n['played_time']-epoch+offset if n['played_time'] is not None else None} for n in telemetry['notes']]
    live={(n['grid_tick'],n['instrument']):n for n in notes}
    pairs=[(live[(n['grid_tick'],n['instrument'])],n) for n in precise['notes'] if n['status']!='missed' and (n['grid_tick'],n['instrument']) in live and live[(n['grid_tick'],n['instrument'])]['status']!='missed']
    agree=sum(a['status']==b['status'] for a,b in pairs);ratio=agree/len(pairs) if pairs else 0
    row=dict(song=song,level=level,sample_rate=44100,method='hmm',L2=detection,L4=dict(matched_both=len(pairs),agree=agree,ratio=ratio),
             L2_pass=detection['recall']>=.90 and detection['precision']>=.85,L4_pass=ratio>=.85,measurement='same single headless stream used for L1/L2/L4')
    write(OUT/'live'/song/f'lv{level}/44100-hmm-bands-metrics.json',row)
    write(OUT/'live'/song/f'lv{level}/precise.json',precise)
    return row

def confirmation():
    frozen=barrier();prep=verify_prep();ledger_path=OUT/'confirmation.json'
    ledger=dict(status='running',started=datetime.now(timezone.utc).isoformat(),code_commit=frozen['code_commit'],prep=prep,
                label='확인용, 1회',hama_independent=False,completed=[],errors=[])
    # Exclusive creation is the charge. Any failure consumes the campaign;
    # there is no resume command that can secretly rerun a measured level.
    with ledger_path.open('x',encoding='utf-8') as f:json.dump(ledger,f,ensure_ascii=False,indent=2)
    progress('확인용, 1회','고정 커밋·PREP 완료·파일 SHA 확인 후 1회 장부 생성. 하마는 사전 노출로 독립 확인 자격 없음.')
    from scripts.round08_pdf import evaluate,BASE,PATTERNS
    from scripts.round08_live import real,synthetic
    from scripts.round08_browser import Session,latency
    pdf_rows=[];live_rows=[];ui_rows=[];prepared={}
    try:
        # Tuning's remaining full-speed browser runs use CPU only after its
        # Cheongrok I2 job completes. GPU preparation is serialized here; the
        # headless port is never reused until the tuning server releases it.
        for song,level in CONFIRMATION:
            try:prepared[song,level]=prepare(song,level)
            except Exception as exc:
                ledger['errors'].append(dict(song=song,level=level,phase='prepare',error=str(exc),trace=traceback.format_exc()))
                write(ledger_path,ledger)
            progress('확인용, 1회',f'{song} Lv{level}: 고정 분리·정밀 점검 입력 준비 처리. 아직 가져오기/실시간 수치 재선택 없음.')
        waiting=time.monotonic()
        while True:
            with socket.socket() as connection:busy=connection.connect_ex(('127.0.0.1',8769))==0
            if not busy:break
            if time.monotonic()-waiting>3*3600:raise RuntimeError('Isolated tuning port still busy; no process stopped')
            time.sleep(5)
        with Session() as session:
            for song,level in CONFIRMATION:
                if (song,level) not in prepared:continue
                try:
                    barrier();meta=prepared[song,level]
                    sid=session.upload(next(BASE.glob(PATTERNS[song].format(level=level))));jid,score=session.exercise(sid)
                    pdf_rows.append(evaluate(song,level,score))
                    ref=read(meta['reference_overlay']);offset=max(0,ref['first_downbeat_seconds'])
                    telemetry=session.play(jid,Path(meta['stem']),offset)
                    write(OUT/'browser'/song/f'lv{level}-telemetry.json',telemetry)
                    l1=latency(telemetry,ref,offset);write(OUT/'browser'/song/f'lv{level}-latency.json',l1)
                    ui_rows.append(dict(song=song,level=level,P4=True,L1={k:v for k,v in l1.items() if k!='pairs'}))
                    live_rows.append(browser_metrics(song,level,score,telemetry,meta))
                    live_rows.append(real(song,level,48000))
                    ledger['completed'].append(dict(song=song,level=level))
                except Exception as exc:
                    ledger['errors'].append(dict(song=song,level=level,error=str(exc),trace=traceback.format_exc()))
                write(ledger_path,ledger)
                progress('확인용, 1회',f'{song} Lv{level} 캠페인 처리 완료. 재실행·재선택 없음.')
        synthetic_rows=[synthetic(seed,sr) for seed in frozen['synthetic_B'] for sr in frozen['sample_rates']]
        write(OUT/'live/synthetic-B.json',synthetic_rows)
    except Exception as exc:ledger['errors'].append(dict(error=str(exc),trace=traceback.format_exc()))
    finally:
        ledger.update(status='finished',finished=datetime.now(timezone.utc).isoformat())
        write(ledger_path,ledger);write(OUT/'pdf/confirmation.json',pdf_rows);write(OUT/'live/confirmation.json',live_rows);write(OUT/'browser/confirmation.json',ui_rows)
        progress('확인용 종료','1회 캠페인 종료. 확인용 결과를 본 뒤 코드·매개변수·선택 변경 금지. 저장된 측정 결과로 보고서만 작성.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','check','confirmation']);a=p.parse_args()
    if a.action=='freeze':print(freeze())
    elif a.action=='check':print(barrier()['code_commit'])
    else:confirmation()
