"""Exclusive post-commit F/Letter campaign. No retry/resume path."""
import argparse, json, os, subprocess, time, traceback
from concurrent.futures import ThreadPoolExecutor,as_completed
from copy import deepcopy
from datetime import datetime,timezone
from scripts.round12_common import *

FREEZE=ROOT/'docs/ai/results/ROUND-12-freeze.json'
CONFIRMATION=[('letter',n,'*유다빈*Letter*Lv{level}*') for n in (1,2,3)]
VIDEO_BASE=__import__('pathlib').Path('C:/Users/ho270/OneDrive/바탕 화면/드럼 영상')

def code_files():
    from scripts.round09_confirmation import code_files as previous
    return previous()

def freeze():
    protection();paths=[p.relative_to(ROOT).as_posix() for p in code_files()]
    assert not subprocess.check_output(['git','diff','HEAD','--',*paths],cwd=ROOT,text=True).strip(),'Commit all implementation and measurements first'
    subprocess.run(['git','ls-files','--error-unmatch','--',*paths],cwd=ROOT,check=True,capture_output=True)
    value=dict(code_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        files={p:digest(ROOT/p) for p in paths},seeds_F=list(SEEDS_F),
        confirmation=[dict(song=s,level=n,pattern=p) for s,n,p in CONFIRMATION],sample_rates=[44100,48000],one_shot=True,
        method_commit='52cb615',thresholds=dict(T1_median_ms=5,T1_p95_ms=15,T1_agreement=.97,T1_bpm=1,
        T2_median_ms=10,T2_p95_ms=25,T2_recall=.90,T3_position_beats=.25,T3_position_ratio=.95,T3_sign_ratio=.95,
        T4_ms=5,L1_p95_ms=250,L3_accuracy=.95,L3_bars=2,L3_bpm=2,P2=.98,C1_ms=3),
        at=datetime.now(timezone.utc).isoformat())
    write(FREEZE,value);return value

def barrier():
    value=read(FREEZE);protection()
    for name,sha in value['files'].items():assert digest(ROOT/name)==sha,'Frozen file changed: '+name
    subprocess.run(['git','merge-base','--is-ancestor',value['code_commit'],'HEAD'],cwd=ROOT,check=True,capture_output=True)
    return value

def score_reference(score):
    ref=deepcopy(score);ref['first_downbeat_seconds']=0.;ref['selected_measures']=[b['number'] for b in ref['bars']]
    ref['unfolded_total_measures']=len(ref['bars']);return ref

def acoustic_reference(score,mix):
    import numpy as np
    import soundfile as sf
    from evaluation.clock import envelopes,template,correlate,overlay,METHOD
    ref=score_reference(score);audio,sr=sf.read(mix,dtype='float32',always_2d=True);t,energy=envelopes(audio,sr)
    offsets=np.arange(3001)/100.;curves=[]
    for name in ('kick','snare'):
        times=template(ref,name)
        # Keep the full template, including its tail. Trimming 30 seconds
        # for every candidate makes repeated grooves indistinguishable and
        # can choose a later bar. Out-of-file expected attacks contribute 0.
        if len(times):curves.append(np.array([np.interp(times+d,t,energy[name],left=0,right=0).mean() for d in offsets]))
    if not curves:raise ValueError('No acoustic score anchors for declared 0..30s search')
    objective=np.mean(curves,axis=0);initial=float(offsets[int(np.argmax(objective))]);ref['first_downbeat_seconds']=initial
    correction=correlate(ref,t,energy);ref=overlay(ref,correction)
    return ref,dict(method=METHOD,coarse_search=dict(start=0,end=30,step=.01,tie='earliest',initial=initial),
                    correction={k:v for k,v in correction.items() if k!='curve'},
                    limitation='PDF import and automatic acoustic alignment are not human-reviewed truth')

def wait_gpu():
    from scripts.round08_browser import active_gpu_jobs
    started=time.monotonic()
    while active_gpu_jobs():
        if time.monotonic()-started>10800:raise RuntimeError('User GPU queue stayed busy; no overlapping GPU job started')
        time.sleep(30)

def prepare(song,level,pattern):
    assert read(OUT/'confirmation.json')['status']=='running';barrier()
    matches=[p for base in (VIDEO_BASE,VIDEO_BASE/'합주용 영상') for p in base.glob(pattern.format(level=level)) if p.suffix.lower() in ('.mp4','.mkv','.webm','.mov')]
    assert len(matches)==1,f'Expected exactly one declared Lv{level} video; found {len(matches)}'
    source=matches[0];dest=MEDIA/'confirmation-inputs'/song/f'lv{level}';dest.mkdir(parents=True,exist_ok=True)
    from backend.app import runtime
    decoded=dest/'audio.wav'
    subprocess.run([str(runtime.BIN/'ffmpeg.exe'),'-nostdin','-loglevel','error','-i',str(source),'-vn','-ac','2','-ar','44100',str(decoded)],check=True,capture_output=True)
    wait_gpu()
    from backend.app.pipeline.separate import separate
    audio=separate(decoded,dest/'separated')
    from scripts.round08_pdf import BASE as PDF_BASE
    from backend.app.scores.importer import read_pdf
    pdfs=list(PDF_BASE.glob(f'*유다빈*Letter*Lv{level}.pdf'));assert len(pdfs)==1,'Expected exactly one declared confirmation PDF'
    score=read_pdf(pdfs[0]);write(dest/'import.json',score)
    ref,clock=acoustic_reference(score,decoded);write(dest/'reference-overlay.json',ref);write(dest/'acoustic-clock.json',clock)
    item=dict(song=song,level=level,stem=str(audio),score=str(dest/'import.json'),reference=str(dest/'reference-overlay.json'),
              offset=ref['first_downbeat_seconds'],pdf=str(pdfs[0]),source_sha256=digest(source),stem_sha256=digest(audio),clock=clock)
    from scripts.round09_onset import offline_onsets,METHOD as SIGNAL_METHOD
    from scipy.signal import resample_poly
    import soundfile as sf
    import numpy as np
    data,sr=sf.read(audio,dtype='float32',always_2d=True)
    from fractions import Fraction
    ratio=Fraction(44100,sr);mono=resample_poly(data.mean(axis=1),ratio.numerator,ratio.denominator).astype('float32')
    offline=offline_onsets(mono,44100)
    write(MEDIA/f'real/{song}/lv{level}/44100/offline.json',dict(method=SIGNAL_METHOD,times=offline,source_sha256=digest(audio)))
    write(dest/'meta.json',item);return item

def confirmation():
    value=barrier();head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    remote=subprocess.check_output(['git','ls-remote','origin','refs/heads/feat/round-12-timing'],cwd=ROOT,text=True).split()[0]
    assert head==remote,'Push freeze before charging confirmation'
    path=OUT/'confirmation.json'
    ledger=dict(status='running',label='확인용, 1회',frozen_commit=value['code_commit'],pushed_commit=head,
                started=datetime.now(timezone.utc).isoformat(),completed=[],errors=[])
    with path.open('x',encoding='utf-8') as f:json.dump(ledger,f,ensure_ascii=False,indent=2)
    progress('확인용, 1회 시작','푸시·동결 SHA 확인 후 배타 장부 생성. F 최초 생성과 지정 영상/PDF 3개 최초 사용. 이후 코드·방법 변경 및 재실행 금지.')
    from scripts.round12_measure import synthetic
    from scripts.round12_real import measure
    from scripts.round12_browser import Session,Headless
    from scripts.round12_latency import play
    from scripts import round12_latency as latency_engine
    synthetic_rows=[];real_rows=[];latency_rows=[];prepared=[]
    def error(phase,**context):
        ledger['errors'].append(dict(phase=phase,**context,error=traceback.format_exc()));write(path,ledger)
    try:
        for seed in SEEDS_F:
            for sr in (44100,48000):
                try:barrier();synthetic_rows.append(synthetic(seed,sr));ledger['completed'].append(f'F/{seed}/{sr}')
                except Exception:error('synthetic',seed=seed,sr=sr)
                write(OUT/'synthetic-F.json',synthetic_rows);write(path,ledger)
        for song,level,pattern in CONFIRMATION:
            try:prepared.append(prepare(song,level,pattern));ledger['completed'].append(f'prepare/{song}/{level}')
            except Exception:error('prepare',song=song,level=level)
            write(path,ledger);progress('확인용, 1회',f'Lv{level} 입력·GPU 직렬 분리·PDF·소리 시계 준비 처리. 오류도 보존.')
        for item in prepared:
            for sr in (44100,48000):
                try:barrier();real_rows.append(measure(item,sr));ledger['completed'].append(f'T2/{item["level"]}/{sr}')
                except Exception:error('T2',level=item['level'],sr=sr)
                write(OUT/'real-confirmation.json',real_rows);write(path,ledger)
        # Independent port: tuning can finish its immutable full streams while
        # this campaign prepares/plays held-out material. GPU work stays serial.
        latency_engine.BASE='http://127.0.0.1:8815'
        with Session(8815) as session:
            jobs=[]
            for item in prepared:
                try:jid=session.upload_pdf(__import__('pathlib').Path(item['pdf']))
                except Exception:error('UI upload',level=item['level']);continue
                jobs.extend((item,screen,jid) for screen in ('live','beat'))
            def work(job):
                browser=Headless(session.dest)
                try:barrier();return play(browser,*job)
                finally:browser.close()
            with ThreadPoolExecutor(max_workers=4) as pool:
                futures={pool.submit(work,job):job for job in jobs}
                for future in as_completed(futures):
                    item,screen,_=futures[future]
                    try:latency_rows.append(future.result());ledger['completed'].append(f'L1/{item["level"]}/{screen}')
                    except Exception:error('L1',level=item['level'],screen=screen)
                    write(OUT/'latency-confirmation.json',latency_rows);write(path,ledger)
                    progress('확인용, 1회',f'Lv{item["level"]} {screen} 전체 파일 실제 속도 측정 처리. 재실행 없음.')
        barrier()
    finally:
        ledger['status']='finished';ledger['ended']=datetime.now(timezone.utc).isoformat();write(path,ledger)
        progress('확인용, 1회 종료',f'확인 소진. 완료 단계{len(ledger["completed"])}, 오류{len(ledger["errors"])}. 저장된 수치로만 최종 보고. 코드 수정·재측정 금지.',
                 '확인용 1회 종료. 미달·오류·누락은 FAIL로 보고하며 확인용은 다시 쓰지 않음.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','check','confirm']);a=p.parse_args()
    if a.action=='freeze':print(freeze()['code_commit'])
    elif a.action=='check':print(barrier()['code_commit'])
    else:confirmation()
