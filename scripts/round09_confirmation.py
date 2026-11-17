"""One exclusive post-commit confirmation campaign. No retry/resume path."""
import argparse,os,sys,subprocess,time,traceback
from datetime import datetime,timezone
from scripts.round09_common import *

FREEZE=ROOT/'docs/ai/results/ROUND-09-freeze.json'
CONFIRMATION=[('geudae',n,'*그대만*Lv{level}*') for n in (1,2)]+[('fire',n,'*불*Lv{level}*') for n in (1,2,3)]
VIDEO_BASE=Path('C:/Users/ho270/OneDrive/바탕 화면/드럼 영상/합주용 영상')

def code_files():
    return sorted({*ROOT.glob('backend/app/**/*.py'),*ROOT.glob('frontend/*.mjs'),*ROOT.glob('frontend/*.js'),*ROOT.glob('frontend/*.html'),*ROOT.glob('frontend/*.css'),
        *ROOT.glob('scripts/*.py'),*ROOT.glob('scripts/*.mjs'),*ROOT.glob('evaluation/*.py'),*ROOT.glob('tests/*.py'),*ROOT.glob('tests/*.mjs'),
        ROOT/'docs/runtime-config.json',ROOT/'docs/model-lock.json',ROOT/'docs/render-lock.json'})

def freeze():
    protection();paths=[p.relative_to(ROOT).as_posix() for p in code_files()]
    assert not subprocess.check_output(['git','diff','HEAD','--',*paths],cwd=ROOT,text=True).strip(),'Commit implementation and measurement before freezing'
    for p in paths:subprocess.run(['git','ls-files','--error-unmatch',p],cwd=ROOT,check=True,capture_output=True)
    value=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),files={p:digest(ROOT/p) for p in paths},
        seeds_C=list(SEEDS_C),seeds_D=list(SEEDS_D),confirmation=[dict(song=s,level=n,pattern=p) for s,n,p in CONFIRMATION],
        sample_rates=[44100,48000],one_shot=True,offline_method='scripts/round09_onset.py committed before tuning video T2',
        thresholds=dict(T1_median_ms=5,T1_p95_ms=15,T1_agreement=.97,T1_bpm=1,T2_median_ms=10,T2_p95_ms=25,T2_recall=.90,
                        T3_position_beats=.25,T3_position_ratio=.95,T3_sign_ratio=.95,T4_ms=5,L1_p95_ms=250,L3_accuracy=.95,L3_bars=2,L3_bpm=2,P2=.98),
        at=datetime.now(timezone.utc).isoformat())
    write(FREEZE,value);return value

def barrier():
    frozen=read(FREEZE)
    for name,sha in frozen['files'].items():assert digest(ROOT/name)==sha,'Frozen file changed: '+name
    assert subprocess.run(['git','merge-base','--is-ancestor',frozen['code_commit'],'HEAD'],cwd=ROOT,capture_output=True).returncode==0
    protection();return frozen

def wait_gpu():
    from scripts.round08_browser import active_gpu_jobs
    while active_gpu_jobs():time.sleep(30)

def prepare(song,level,pattern):
    ledger=read(OUT/'confirmation.json');assert ledger['status']=='running';barrier()
    # These directory/file contents are first opened only after the barrier
    # and exclusive ledger. All decoded audio and stems remain in local var.
    matches=list(VIDEO_BASE.glob(pattern.format(level=level)))
    matches=[p for p in matches if p.suffix.lower() in ('.mp4','.mkv','.mov','.webm')]
    assert len(matches)==1,f'Expected exactly one {song} Lv{level} video, found {len(matches)}'
    source=matches[0];dest=OUT/'confirmation-inputs'/song/f'lv{level}';dest.mkdir(parents=True,exist_ok=True)
    from backend.app import runtime
    from backend.app.pipeline.separate import separate
    decoded=dest/'audio.wav'
    subprocess.run([str(runtime.BIN/'ffmpeg.exe'),'-nostdin','-loglevel','error','-i',str(source),'-vn','-ac','2','-ar','44100',str(decoded)],check=True,capture_output=True)
    wait_gpu();audio=separate(decoded,dest/'separated')
    from scripts.round08_pdf import BASE as PDF_BASE
    pdf_pattern=('*그대만*Lv{level}.pdf' if song=='geudae' else '*불_Lv{level}.pdf').format(level=level)
    pdfs=list(PDF_BASE.glob(pdf_pattern));assert len(pdfs)==1,'Expected one matching score'
    from backend.app.scores.importer import read_pdf
    score=read_pdf(pdfs[0]);write(dest/'import.json',score)
    item=dict(song=song,level=level,stem=str(audio),offset=0,score=str(dest/'import.json'),pdf=str(pdfs[0]),source_sha256=digest(source),stem_sha256=digest(audio))
    write(dest/'meta.json',item);return item

def confirmation():
    frozen=barrier();head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/feat/round-09-timing'],cwd=ROOT,text=True).split()[0]
    assert remote==head,'Push freeze before confirmation'
    ledger=dict(status='running',label='확인용, 1회',frozen_commit=frozen['code_commit'],pushed_commit=head,started=datetime.now(timezone.utc).isoformat(),completed=[],errors=[])
    path=OUT/'confirmation.json'
    with path.open('x',encoding='utf-8') as f:json.dump(ledger,f,ensure_ascii=False,indent=2)
    progress('확인용, 1회 시작','구현·평가 SHA와 푸시 확인, 배타 장부 생성. 이제 D를 처음 생성하고 미사용 영상 5개를 처음 읽음. 이후 코드·방법 변경 및 재실행 없음.')
    from scripts.round09_measure import synthetic
    from scripts.round09_real import measure
    from scripts.round09_browser import Session,Headless
    from scripts.round09_latency import play
    synthetic_rows=[];real_rows=[];latency_rows=[];prepared=[]
    try:
        for seed in SEEDS_D:
            for sr in (44100,48000):
                try:
                    barrier();synthetic_rows.append(synthetic(seed,sr));ledger['completed'].append(f'D/{seed}/{sr}')
                except Exception as e:ledger['errors'].append(dict(phase='synthetic',seed=seed,sr=sr,error=repr(e),trace=traceback.format_exc()))
                write(path,ledger);write(OUT/'synthetic-D.json',synthetic_rows)
        for song,level,pattern in CONFIRMATION:
            try:prepared.append(prepare(song,level,pattern));ledger['completed'].append(f'prepare/{song}/{level}')
            except Exception as e:ledger['errors'].append(dict(phase='prepare',song=song,level=level,error=repr(e),trace=traceback.format_exc()))
            write(path,ledger);progress('확인용, 1회',f'{song} Lv{level} 준비 처리, GPU 직렬. 확인용 오류·실패도 보존.')
        for item in prepared:
            for sr in (44100,48000):
                try:
                    barrier();real_rows.append(measure(item,sr));ledger['completed'].append(f'T2/{item["song"]}/{item["level"]}/{sr}')
                except Exception as e:ledger['errors'].append(dict(phase='T2',song=item['song'],level=item['level'],sr=sr,error=repr(e),trace=traceback.format_exc()))
                write(path,ledger);write(OUT/'real-confirmation.json',real_rows)
        # Tuning's existing full-file clients may still occupy our isolated
        # port. Wait for their own server to exit; never stop/reuse it.
        import socket
        while True:
            with socket.socket() as connection:busy=connection.connect_ex(('127.0.0.1',8770))==0
            if not busy:break
            time.sleep(3)
        with Session() as session:
            jobs=[]
            for item in prepared:
                try:
                    jid=session.upload_pdf(Path(item['pdf']));jobs.extend((item,screen,jid) for screen in ('live','beat'))
                except Exception as e:ledger['errors'].append(dict(phase='UI upload',song=item['song'],level=item['level'],error=repr(e)))
            from concurrent.futures import ThreadPoolExecutor,as_completed
            def work(job):
                browser=Headless(session.dest)
                try:barrier();return play(browser,*job)
                finally:browser.close()
            with ThreadPoolExecutor(max_workers=4) as pool:
                futures={pool.submit(work,job):job for job in jobs}
                for future in as_completed(futures):
                    item,screen,_=futures[future]
                    try:latency_rows.append(future.result());ledger['completed'].append(f'L1/{item["song"]}/{item["level"]}/{screen}')
                    except Exception as e:ledger['errors'].append(dict(phase='L1',song=item['song'],level=item['level'],screen=screen,error=repr(e),trace=traceback.format_exc()))
                    write(path,ledger);write(OUT/'latency-confirmation.json',latency_rows)
        barrier()
    finally:
        ledger['status']='finished';ledger['ended']=datetime.now(timezone.utc).isoformat();write(path,ledger)
        progress('확인용, 1회 종료',f'캠페인 소진. 완료 단계 {len(ledger["completed"])}, 오류 {len(ledger["errors"])}. 재실행 금지. 저장된 수치만으로 보고.', '확인용 1회 완료. 미달은 FAIL, 누락 숫자는 미검증으로 보고.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',action='store_true');parser.add_argument('--confirm',action='store_true');args=parser.parse_args()
    if args.freeze:freeze()
    elif args.confirm:confirmation()
    else:parser.error('Choose --freeze or --confirm')
