"""Frozen confirmation only, with durable exactly-once inference markers."""
import argparse
import os
import subprocess
import sys
import time
import socket
from collections import defaultdict
from training.common import ROOT,read,write,digest,assert_idle
from scripts.round05_workflow import OUT,REPORT,LEDGER,CONFIRM,TUNING,barrier,status,frozen,bank,stem_for,product_result,real_banks
from scripts.round05_progress import update


def public():
    barrier();os.environ['DRUMSCRIBE_TRANSCRIBER']='real_songs'
    if read(LEDGER).get('public_complete'):raise RuntimeError('Frozen public round already complete')
    status(confirmation_started=True)
    from evaluation.run import evaluate
    from evaluation.g8 import evaluate as g8
    from evaluation.cache import cache_directory
    from evaluation.metrics.summary import aggregate,event_counts
    from scripts.round02_candidates import half
    result={}
    for name in ('drums_only','band_mix'):
        update('C',f'동결 공개세트 {name} 일회 측정. G3/G4/G7/G8 고정 기준 유지.',evaluated=read(LEDGER).get('pichailban_evaluated',False))
        assert_idle();result[name]=evaluate(name)
        manifest=read(ROOT/f'evaluation/datasets/{name}.json');parts=defaultdict(list)
        for item in manifest['tracks']:
            raw=read(cache_directory(manifest,name)/(item['id']+'.json'))
            parts[half(item)].append(event_counts(read(ROOT/item['reference']),raw['events']))
        result[name]['partitions']={key:aggregate(values) for key,values in parts.items()}
        comparison={}
        for mode in ('original','finetuned'):
            directory=ROOT/read(REPORT/f'round-04-public-{mode}.json')[name]['cache_directory']
            values=defaultdict(list)
            for item in manifest['tracks']:
                raw=read(directory/(item['id']+'.json'))
                values[half(item)].append(event_counts(read(ROOT/item['reference']),raw['events']))
            comparison[mode]={key:aggregate(v) for key,v in values.items()}
        comparison['final']=result[name]['partitions']
        result[name]['comparison_partitions']=comparison
    assert_idle();result['g8']=g8(REPORT/'round-05-g8.json')
    write(REPORT/'round-05-public.json',result)
    status(public_complete=True)


def confirmation_bank(song,level,path,mode,with_weak):
    key=f'{song}-lv{level}-{mode}';state=read(LEDGER)
    destination=OUT/song/f'lv{level}/round05/stem-{mode}.json'
    marks=state.get('confirmation_banks',{})
    if marks.get(key)=='started' and not destination.exists():
        raise RuntimeError('Interrupted confirmation decode has no saved output; refusing to infer twice: '+key)
    marks[key]='started';status(confirmation_banks=marks)
    result=bank(path,destination,mode,with_weak=with_weak)
    marks[key]='complete';status(confirmation_banks=marks)
    return result


def real():
    from evaluation.real import assess
    from backend.app.pipeline.ensemble import compose
    selected=barrier();config=selected['composition']
    state=read(LEDGER)
    if state.get('real_complete'):raise RuntimeError('Confirmation already complete; do not evaluate again')
    status(stage='C',confirmation_started=True,confirmation_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
    path=REPORT/'round-05-real.json';rows=read(path) if path.exists() else []
    for song,level in (*TUNING,*CONFIRM):
        key=f'{song}-lv{level}'
        if any(r['song']==song and r['level']==level for r in rows):continue
        if song=='pichailban':
            status(pichailban_evaluation_started=True,pichailban_evaluated=True)
        update('C',f'동결 구성 일회 확인: {song} Lv{level}. 원본/미세조정/최종 3개만 집계, 후보 재선택 금지.',evaluated=read(LEDGER).get('pichailban_evaluated',False))
        frozen(song);reference=read(OUT/song/f'lv{level}.reference.json')
        stem=stem_for(song,level);variants={};duration=None
        needed=set(config.values())|{'original-w1h1','finetuned-w0h0'}
        for mode in ('original','finetuned'):
            dest=OUT/song/f'lv{level}/round05/stem-{mode}.json'
            if (song,level) in TUNING:
                item=read(dest)
            elif song in ('shutdown','cheongrok'):
                # Original and tuned baselines already frozen in ROUND-04.
                if not any(p.startswith(mode+'-') for p in config.values()):continue
                item=confirmation_bank(song,level,stem,mode,any(p.startswith(mode+'-w1') for p in config.values()))
            else:
                item=confirmation_bank(song,level,stem,mode,any(p.startswith(mode+'-w1') for p in needed))
            variants.update(item['variants']);duration=item['duration']
        if song in ('shutdown','cheongrok'):
            before=read(OUT/song/f'lv{level}/round03-final/result.json')
            tuned=read(OUT/song/f'lv{level}/round04-final/result.json')
            duration=before['raw']['duration']
        else:
            before=product_result(song,level,'original-w1h1',variants['original-w1h1'],stem,duration)
            tuned=product_result(song,level,'finetuned-w0h0',variants['finetuned-w0h0'],stem,duration)
        final=product_result(song,level,'final',compose(variants,config),stem,duration)
        rows.append(dict(song=song,level=level,role='confirmation' if (song,level) in CONFIRM else 'selection',
            original=assess(reference,before['raw'],before['beat'],before['notation']),
            finetuned=assess(reference,tuned['raw'],tuned['beat'],tuned['notation']),
            final=assess(reference,final['raw'],final['beat'],final['notation'])))
        write(path,rows)
        print('frozen real',key,[(m,rows[-1][m]['all_micro']['f1']) for m in ('original','finetuned','final')],flush=True)
    status(real_complete=True,pichailban_evaluated=True)


def benchmark():
    import httpx
    from backend.app import runtime
    barrier();folder=OUT/'gaehwa/round05-benchmark';folder.mkdir(exist_ok=True)
    clip=folder/'four-minutes.wav'
    if not clip.exists():
        subprocess.run([str(runtime.BIN/'ffmpeg.exe'),'-v','error','-nostdin','-i',str(OUT/'gaehwa/lv2.wav'),'-t','240',str(clip)],check=True)
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    if port==8000:raise RuntimeError('Reserved user port')
    user_pid=subprocess.check_output(['powershell.exe','-NoProfile','-Command','(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip()
    with (folder/'server.log').open('wb') as log:
        process=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port',str(port),'--job-root',str(folder/'api')],
            stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'DRUMSCRIBE_TRANSCRIBER':'real_songs','PYTHONUTF8':'1'},creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with httpx.Client(base_url=f'http://127.0.0.1:{port}',trust_env=False,timeout=60) as client:
                for _ in range(300):
                    try:
                        if client.get('/health').status_code==200:break
                    except httpx.ConnectError:pass
                    time.sleep(.1)
                else:raise RuntimeError('Health failed')
                assert_idle();start=time.perf_counter()
                with clip.open('rb') as audio:response=client.post('/api/jobs',files={'file':('four-minutes.wav',audio,'audio/wav')})
                response.raise_for_status();job=response.json()['id']
                warned=False
                while time.perf_counter()-start<1800:
                    state=client.get(f'/api/jobs/{job}').json()
                    elapsed=time.perf_counter()-start
                    if elapsed>120 and not warned:
                        update('C','4분 곡 처리 계속. 구성·기준 유지.',immediate=f'4분 곡 처리시간이 2분을 초과함: 경과 {elapsed:.1f}초.',evaluated=read(LEDGER).get('pichailban_evaluated',False));warned=True
                    if state['status'] in ('done','failed'):break
                    time.sleep(.5)
                if state['status']!='done':raise RuntimeError(state)
                elapsed=time.perf_counter()-start
                result=dict(gate='PASS',health=200,port=port,duration=240,wall_seconds=elapsed,pipeline_seconds=state['elapsed_seconds'],
                    port8000_pid_before=user_pid,port8000_pid_after=subprocess.check_output(['powershell.exe','-NoProfile','-Command','(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip(),
                    source='gaehwa Lv2 first240seconds; fresh decode+separation+all selected models+beats+MusicXML; cold isolated server',job=job)
                write(REPORT/'round-05-time-health.json',result);print('4-minute wall seconds',elapsed,flush=True)
        finally:process.terminate();process.wait(timeout=20)


def adoption():
    public=read(REPORT/'round-05-public.json');real=read(REPORT/'round-05-real.json')
    old=read(REPORT/'round-04-public-original.json')
    deltas={};violations=[]
    for name in ('drums_only','band_mix'):
        d=public[name]['micro']['f1']-old[name]['micro']['f1'];deltas[name]=d
        if d<0:violations.append(dict(item=name,delta=d,rule='G3/G4 nondecrease'))
    if max(deltas.values())<.01:violations.append(dict(item='G3/G4 improvement',delta=max(deltas.values()),rule='at least .01'))
    for group,values,baseline in [('G7',public['drums_only']['detail'],old['drums_only']['detail']),('G8',public['g8']['after'],old['g8']['after'])]:
        for name,value in values.items():
            d=value['f1']-baseline[name]['f1'];deltas[group+'.'+name]=d
            if value['reference']>=30 and d<-.02:violations.append(dict(item=group+'.'+name,delta=d,rule='no decrease >.02 with n>=30'))
    by_song=defaultdict(list)
    for row in real:
        if row['role']=='confirmation':by_song[row['song']].append(row)
    def pool(values):
        v={key:sum(x[key] for x in values) for key in ('tp','fp','fn','reference')}
        v['f1']=2*v['tp']/(2*v['tp']+v['fp']+v['fn']);return v
    for song,rows in by_song.items():
        prefix=song
        for name in ('kick','snare','hat'):
            value=pool([row['final']['grid_f1'][name] for row in rows]);baseline=pool([row['original']['grid_f1'][name] for row in rows])
            d=value['f1']-baseline['f1'];deltas[prefix+'.'+name]=d
            if value['reference']>=30 and d<-.02:violations.append(dict(item=prefix+'.'+name,delta=d,rule='no decrease >.02 with n>=30'))
        d=pool([row['final']['all_micro'] for row in rows])['f1']-pool([row['original']['all_micro'] for row in rows])['f1'];deltas[prefix+'.all_micro']=d
        if d<0:violations.append(dict(item=prefix+'.all_micro',delta=d,rule='no detail micro decrease'))
    adopted=not violations
    cfg=read(ROOT/'docs/runtime-config.json');cfg['transcription_checkpoint']='real_songs' if adopted else 'original'
    write(ROOT/'docs/runtime-config.json',cfg)
    write(REPORT/'round-05-adoption.json',dict(adopted=adopted,default=cfg['transcription_checkpoint'],deltas=deltas,violations=violations,
        rule='ROUND-05 section C unchanged; one micro per song by pooling levels TP/FP/FN, same as selection; n<30 report only; all level metrics also reported',configuration_reselected=False))
    update('C',f'일회 확인 완료. 기본 {cfg["transcription_checkpoint"]}; 적용규칙 위반 {len(violations)}항목. 남은 작업: 전체 제품 게이트·표기 조사·최종 보고.',
           immediate='정확도 FAIL/적용규칙 위반은 원수치로 보고. 확인 후 재선택 없음.',evaluated=True)
    print('adoption',adopted,violations,flush=True)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('public','real','benchmark','adoption'));args=p.parse_args()
    globals()[args.stage]()


if __name__=='__main__':main()
