"""ROUND-05 serial, resumable selection workflow. No confirmation reads in A/B.

User reference/audio derivatives stay in var/real. Only aggregate reports commit.
"""
import argparse
import gc
import itertools
import os
from pathlib import Path
import subprocess
import sys
import time
from collections import defaultdict
from training.common import ROOT, BASE, read, write, digest, assert_idle
from scripts.round05_progress import update

OUT=ROOT/'var/real'
LEDGER=OUT/'round05-ledger.json'
REPORT=ROOT/'docs/verification'
POLICIES=tuple(f'{mode}-w{w}h{h}' for mode in ('original','finetuned') for w,h in itertools.product((0,1),repeat=2))
TUNING=(('shutdown',1),('cheongrok',1),('gaehwa',1),('gaehwa',2),('gaehwa',3))
CONFIRM=(('shutdown',2),('cheongrok',2),('pichailban',1),('pichailban',2),('pichailban',3))


def status(**values):
    data=read(LEDGER) if LEDGER.exists() else {}
    data.update(values);write(LEDGER,data)
    return data


def selection_allowed():
    state=read(LEDGER) if LEDGER.exists() else {}
    if any(state.get(key) for key in ('confirmation_started','public_complete','pichailban_evaluation_started','real_complete')):
        raise RuntimeError('Confirmation has started; A/B cannot reset the ledger or reselect a configuration')


def frozen(song):
    if song=='pichailban':barrier()
    base=OUT/song
    if song in ('gaehwa','pichailban'):
        for item in read(base/'freeze.json')['files']:
            if digest(base/item['file'])!=item['sha256']:raise RuntimeError('Frozen reference changed')


def barrier():
    selected=ROOT/'training/round05-selection.json'
    subprocess.run(['git','ls-files','--error-unmatch',str(selected)],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','diff','--quiet','HEAD','--',str(selected)],check=True)
    data=read(selected)
    if digest(ROOT/data['checkpoint']/'model.safetensors')!=data['weights_sha256']:raise RuntimeError('Weights changed')
    # The executable composition and all model/postprocessing code are committed.
    subprocess.run(['git','diff','--quiet','HEAD','--','backend','scripts/round05_workflow.py'],check=True)
    return data


def source_for(song,level):
    if song=='pichailban':barrier()
    base=OUT/song
    return base/f'lv{level}.wav'


def stem_for(song,level):
    source=source_for(song,level)
    base=OUT/song
    if song in ('shutdown','cheongrok'):
        result=read(base/f'lv{level}/round04-final/result.json')
        old=base/'round04-api/jobs'/result['state']['id']/'separated/drums.wav'
        if old.exists():return old
    target=base/f'lv{level}/round05/separated/drums.wav'
    if not target.exists():
        from backend.app.pipeline.separate import separate,model
        marker=target.parent/'started.json'
        if song=='pichailban':
            if marker.exists():raise RuntimeError('Interrupted confirmation separation; refuse duplicate execution')
            write(marker,dict(started=True,source_sha256=digest(source)))
        assert_idle();started=time.perf_counter()
        separate(source,target.parent)
        write(target.parent/'timing.json',dict(seconds=time.perf_counter()-started,source_sha256=digest(source),stem_sha256=digest(target)))
        model.cache_clear();gc.collect()
        import torch
        torch.cuda.empty_cache()
    return target


def bank(path,destination,mode, *, with_weak=True):
    """One model decode bank shared by postprocessing comparisons, never training."""
    import soundfile as sf
    import torch
    from backend.app.pipeline.transcribe import _load_model,normalize_peak
    from backend.app.pipeline.candidates import decoded,overlap_events,weak_events,weak_onsets_only
    from backend.app.pipeline.toms import centroids,reassign
    from backend.app.pipeline.details import hat_features,reclassify_hats
    checkpoint=BASE if mode=='original' else ROOT/read(ROOT/'training/selection.json')['checkpoint']
    signature=dict(audio_sha256=digest(path),weights_sha256=digest(checkpoint/'model.safetensors'),weak=with_weak)
    if destination.exists():
        result=read(destination)
        if result['signature']!=signature:raise RuntimeError('Bank identity mismatch')
        return result
    assert_idle();started=time.perf_counter()
    model=_load_model(str(checkpoint))
    samples,sr=sf.read(path,dtype='float32',always_2d=True)
    wave=model._prepare_waveform(torch.from_numpy(samples.mean(axis=1).copy()),sr)
    wave,normalization=normalize_peak(wave);duration=len(samples)/sr
    primary=decoded(model,wave,duration)
    overlap=overlap_events(model,wave,duration,primary)
    raw={0:overlap}
    if with_weak:raw[1]=weak_onsets_only(overlap,weak_events(model,wave,duration,overlap))
    variants={}
    for w,events in raw.items():
        events=reassign(events,centroids(path,events),'spectral_adaptive')
        features=hat_features(path,events)
        for h in (0,1):
            variants[f'{mode}-w{w}h{h}']=reclassify_hats(events,'sustain050',features=features) if h else events
    result=dict(signature=signature,duration=duration,elapsed_seconds=time.perf_counter()-started,normalization=normalization,variants=variants)
    write(destination,result)
    print('bank',destination,round(result['elapsed_seconds'],2),flush=True)
    _load_model.cache_clear();del model;gc.collect();torch.cuda.empty_cache()
    return result


def real_banks(song,level,unseparated=False):
    base=OUT/song/f'lv{level}/round05';base.mkdir(parents=True,exist_ok=True)
    stem=source_for(song,level) if unseparated else stem_for(song,level)
    results={}
    for mode in ('original','finetuned'):
        item=bank(stem,base/f'{"mix" if unseparated else "stem"}-{mode}.json',mode)
        results.update(item['variants'])
    return dict(variants=results,duration=item['duration'])


def product_result(song,level,policy,events,stem,duration):
    from backend.app.pipeline.beats import track
    from backend.app.notation.score import write_score
    dest=OUT/song/f'lv{level}/round05/{policy}'
    path=dest/'result.json'
    if path.exists():return read(path)
    dest.mkdir(parents=True,exist_ok=True)
    beat=track(stem,events)
    window=[e for e in events if beat.get('performance_start',0)<=e['onset']<beat.get('performance_end',duration)]
    notation=write_score(window,beat.get('performance_end',duration),beat['bpm'],beat['first_beat'],dest/'score.musicxml')
    notation.pop('events')
    data=dict(raw=dict(events=events,duration=duration),beat=beat,notation=notation)
    write(path,data);return data


def legacy_parity():
    from evaluation.real import assess
    old=subprocess.check_output(['git','show','f1febf6:evaluation/real.py'],text=True,encoding='utf-8')
    namespace={'__file__':str(ROOT/'evaluation/real.py'),'__name__':'legacy_real'};exec(old,namespace)
    checks=[]
    for song in ('shutdown','cheongrok'):
        for level in (1,2):
            ref=read(OUT/song/f'lv{level}.reference.json')
            for version in ('round03-final','round04-final'):
                data=read(OUT/song/f'lv{level}/{version}/result.json')
                before=namespace['assess'](ref,data['raw'],data['beat'],data['notation'])
                after=assess(ref,data['raw'],data['beat'],data['notation'])
                after['grid_f1'].pop('pedal_hat')
                checks.append(dict(song=song,level=level,version=version,identical=before==after))
    if not all(x['identical'] for x in checks):raise RuntimeError('Legacy score regression')
    write(REPORT/'round-05-evaluator-parity.json',dict(checks=checks,gate='PASS'))


def a():
    selection_allowed()
    from evaluation.real import assess
    legacy_parity();status(stage='A',pichailban_evaluated=False)
    baseline=[];diagnostics=[]
    for song,level in TUNING:
        frozen(song)
        update('A',f'{song} Lv{level} 기준선·분리 전후×두 모델×후처리4조합 측정. 피차일반 미열람.')
        reference=read(OUT/song/f'lv{level}.reference.json')
        for mix in (False,True):
            data=real_banks(song,level,mix)
            for policy,events in data['variants'].items():
                metric=assess(reference,dict(events=events,duration=data['duration']))
                diagnostics.append(dict(song=song,level=level,input='mix' if mix else 'stem',policy=policy,metrics=metric))
                if not mix and policy in ('original-w1h1','finetuned-w0h0'):
                    result=product_result(song,level,policy,events,stem_for(song,level),data['duration'])
                    baseline.append(dict(song=song,level=level,policy=policy,metrics=assess(reference,result['raw'],result['beat'],result['notation'])))
        write(REPORT/'round-05-baseline.json',baseline)
        write(REPORT/'round-05-diagnosis.json',diagnostics)
    status(stage='A_complete');update('B','A 완료. 원인·후처리 비교 결과를 확인한 뒤 조정용 E-GMD 제약과 실제3곡 평균으로 후보 선택. 피차일반 미실행.')


def compose(variants,config):
    """Exclusive instrument-family ownership; no union duplicates or relabeling.

    Hats all come from one model/policy, crash from one, all other instruments
    from one. Simultaneous different instruments are legitimate chords. Exact
    same-instrument duplicate onsets retain higher velocity, then stable order.
    """
    hats={'open_hat','closed_hat','pedal_hat'}
    events=[]
    for key in ('rest','hat','crash'):
        for e in variants[config[key]]:
            owner='hat' if e['instrument'] in hats else 'crash' if e['instrument']=='crash' else 'rest'
            if key==owner:events.append(dict(e))
    unique={}
    for e in events:
        key=(e['instrument'],e['onset'])
        if key not in unique or e['velocity']>unique[key]['velocity']:unique[key]=e
    return sorted(unique.values(),key=lambda e:(e['onset'],e['model_pitch']))


def candidates():
    result={p:dict(rest=p,hat=p,crash=p) for p in POLICIES}
    for rest in ('finetuned-w0h0','finetuned-w1h0'):
        for hat in POLICIES:
            for crash in ('original-w0h0','original-w1h0','finetuned-w0h0','finetuned-w1h0'):
                key=f'rest:{rest}|hat:{hat}|crash:{crash}'
                result[key]=dict(rest=rest,hat=hat,crash=crash)
    return result


def public_selection():
    from scripts.round02_candidates import half
    rows=[]
    for name in ('drums_only','band_mix'):
        manifest=read(ROOT/f'evaluation/datasets/{name}.json')
        for item in manifest['tracks']:
            if half(item)!='selection':continue
            update('B',f'E-GMD 선택용 {name}/{item["id"]} 두 모델 후처리 측정; 확인용 미열람.')
            path=ROOT/item['audio'];dest=ROOT/'var/round05/public-selection'/name/item['id'];variants={}
            if digest(path)!=item['audio_sha256']:raise RuntimeError('Audio changed')
            if name=='band_mix':
                path=ROOT/read(REPORT/'round-04-public-original.json')[name]['cache_directory']/item['id']/'drums.wav'
                if not path.is_file():raise RuntimeError('Frozen selection stem missing')
            for mode in ('original','finetuned'):
                variants.update(bank(path,dest/(mode+'.json'),mode)['variants'])
            rows.append(dict(id=item['id'],set=name,reference=read(ROOT/item['reference']),variants=variants))
    return rows


def b():
    selection_allowed()
    from evaluation.real import assess
    from evaluation.metrics.summary import event_counts,aggregate
    if read(LEDGER).get('stage') not in ('A_complete','B'):raise RuntimeError('A must finish first')
    status(stage='B')
    update('B','조정용 E-GMD와 실제3곡으로 사전 후보군(단독8+악기군결합64) 비교. 추가 학습 없음; 확인용 미열람.')
    public=public_selection();real=[]
    for song,level in TUNING:
        real.append((song,level,read(OUT/song/f'lv{level}.reference.json'),real_banks(song,level)))
    baseline={name:aggregate([event_counts(r['reference'],r['variants']['finetuned-w0h0']) for r in public if r['set']==name])['micro']['f1'] for name in ('drums_only','band_mix')}
    results={}
    for name,config in candidates().items():
        egmd={name:aggregate([event_counts(r['reference'],compose(r['variants'],config)) for r in public if r['set']==name]) for name in baseline}
        songs=defaultdict(list);levels={}
        for song,level,ref,data in real:
            metric=assess(ref,dict(events=compose(data['variants'],config),duration=data['duration']))
            songs[song].append(metric['all_micro']);levels[f'{song}-lv{level}']=metric
        # Each song contributes one micro-F1. Pool its levels' TP/FP/FN before
        # taking the equally weighted mean over the three tuning songs.
        means={song:2*sum(x['tp'] for x in v)/sum(2*x['tp']+x['fp']+x['fn'] for x in v) for song,v in songs.items()}
        results[name]=dict(config=config,egmd=egmd,eligible=all(egmd[s]['micro']['f1']>=baseline[s]-.01 for s in baseline),
                           song_means=means,objective=sum(means.values())/len(means),real=levels)
    eligible=[k for k,v in results.items() if v['eligible']]
    # Fixed tie break: fewer model passes, fewer weak passes, lexical key.
    def rank(k):
        cfg=results[k]['config'];models={v.split('-')[0] for v in cfg.values()}
        return (-results[k]['objective'],len(models),sum('w1' in v for v in set(cfg.values())),k)
    choice=min(eligible,key=rank)
    selected=dict(name=choice,composition=results[choice]['config'],checkpoint=read(ROOT/'training/selection.json')['checkpoint'],
        weights_sha256=read(ROOT/'training/selection.json')['weights_sha256'],
        tom_postprocess='spectral_adaptive',ownership='exclusive family, exact duplicate keeps maximum velocity; cross-instrument chords preserved',
        selection_rule='mean of three song micro-F1 values (gaehwa levels pool TP/FP/FN within song), both E-GMD drums_only/band_mix selection basic micro >= finetuned alone - .01; ties fewer models, weak passes, lexical',
        egmd_finetuned_baseline=baseline,objective=results[choice]['objective'],
        pichailban_not_accessed=True,additional_training=False)
    selected['checkpoint_files']={n:digest(ROOT/selected['checkpoint']/n) for n in ('model.safetensors','config.json','adt_config.yaml')}
    selected['original_files']={n:digest(BASE/n) for n in ('model.safetensors','config.json','adt_config.yaml')}
    write(ROOT/'training/round05-selection.json',selected)
    write(REPORT/'round-05-selection.json',dict(selected=selected,candidates=results,public_tracks=[r['id'] for r in public]))
    status(stage='B_selected',selected=choice)
    update('B',f'후보 선택 완료: {choice}, 실제3곡 평균 {selected["objective"]:.6f}. 제품 연결·테스트 후 동결 commit/push 필요. 확인용 미실행.')
    print('SELECTED',selected,flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage',choices=('a','b'))
    args=parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    globals()[args.stage]()


if __name__=='__main__':main()
