"""Fresh inference verification after selection; never changes the selected policy.

Reuses the frozen separated input WAVs, not predictions. Public scores are
recomputed from newly decoded events; real-song timing and notation also rerun.
"""
import argparse
import os
from pathlib import Path
from training.common import ROOT, CONFIG, read, write, digest, assert_idle


def configure():
    import torch
    cfg=read(CONFIG)
    torch.cuda.set_per_process_memory_fraction(cfg['cuda_allocator_limit_gib']*1024**3/torch.cuda.get_device_properties(0).total_memory)


def reproduce():
    os.environ['DRUMSCRIBE_TRANSCRIBER']='finetuned'
    configure()
    from backend.app.pipeline.transcribe import transcribe, inference_signature
    from backend.app.pipeline.beats import track as beats
    from backend.app.notation.score import write_score
    from evaluation import cache, run, g8
    from evaluation.real import assess
    from evaluation.velocity import recall_bands
    stock=cache.cache_directory
    root=ROOT/'var/models/finetune/reproduction'
    def fresh(manifest,name):
        old=stock(manifest,name)
        return root/'public'/old.relative_to(ROOT/'var/evaluation')
    originals=read(ROOT/'docs/verification/round-04-public-finetuned.json')
    checks=[];seen=set()
    for name in ('drums_only','band_mix','drums_only_g8'):
        manifest=read(ROOT/f'evaluation/datasets/{name}.json')
        base=read(ROOT/'evaluation/datasets/drums_only.json')
        for index,item in enumerate(manifest['tracks']):
            selected=base if name=='drums_only_g8' and index<len(base['tracks']) else manifest
            selected_name='drums_only' if selected is base else name
            old=stock(selected,selected_name)/(item['id']+'.json')
            if old in seen:continue
            seen.add(old);expected=read(old)
            source=old.parent/item['id']/'drums.wav' if name=='band_mix' else ROOT/item['audio']
            assert source.is_file(),source
            assert_idle();prediction=transcribe(source)
            exact=prediction['events']==expected['events'] and prediction['inference']==expected['inference']
            checks.append(dict(set=name,id=item['id'],events=len(prediction['events']),exact=exact,
                               velocity_exact=recall_bands(read(ROOT/item['reference']),prediction['events'])==recall_bands(read(ROOT/item['reference']),expected['events'])))
            prediction['audio_sha256']=item['audio_sha256']
            write(fresh(selected,selected_name)/(item['id']+'.json'),prediction)
            print('Fresh checkpoint inference',name,item['id'],exact,flush=True)
    cache.cache_directory=run.cache_directory=g8.cache_directory=fresh
    score_checks={}
    for name in ('drums_only','band_mix'):
        measured=run.evaluate(name,cache_only=True)
        fields=('micro','per_class','track_mean_f1','detail','individual_toms','reference_velocity_ge_32','confusion','gate','G7')
        score_checks[name]={key:measured[key]==originals[name][key] for key in fields}
    measured=g8.evaluate(root/'g8.json')
    score_checks['g8']={key:measured[key]==originals['g8'][key] for key in ('after','confusion','gate')}
    real_checks=[]
    for song in ('shutdown','cheongrok'):
        for level in (1,2):
            out=ROOT/'var/real'/song
            previous=read(out/f'lv{level}/round04-final/result.json')
            source=out/'round04-api/jobs'/previous['state']['id']/'separated/drums.wav'
            assert_idle();raw=transcribe(source);beat=beats(source,raw['events'])
            dest=out/f'lv{level}/round04-reproduction';dest.mkdir(exist_ok=True)
            events=raw['events'];duration=raw['duration']
            if 'performance_start' in beat:
                events=[e for e in events if beat['performance_start']<=e['onset']<beat['performance_end']]
                duration=beat['performance_end']
            notation=write_score(events,duration,beat['bpm'],beat['first_beat'],dest/'score.musicxml')
            ref=read(out/f'lv{level}.reference.json')
            measured=assess(ref,raw,beat,notation)
            expected=assess(ref,previous['raw'],previous['beat'],previous['notation'])
            check=dict(song=song,level=level,events_exact=raw['events']==previous['raw']['events'],metrics_exact=measured==expected)
            real_checks.append(check);write(dest/'result.json',dict(raw=raw,beat=beat,notation=notation,check=check))
            print('Fresh real checkpoint evaluation',check,flush=True)
    passed=all(c['exact'] and c['velocity_exact'] for c in checks) and all(all(v.values()) for v in score_checks.values()) and all(c['events_exact'] and c['metrics_exact'] for c in real_checks)
    result=dict(gate='PASS' if passed else 'FAIL',selection_sha256=digest(ROOT/'training/selection.json'),inference=inference_signature(),
                public=checks,public_scores=score_checks,real=real_checks,
                scope='Fresh checkpoint decoding on all public and four real inputs; fixed previously separated stems reused; original separation not repeated; exact events and exact metrics, zero tolerance',
                training_resume_bit_exact=read(ROOT/'docs/verification/round-04-resume.json')['PASS'])
    write(ROOT/'docs/verification/round-04-reproduction.json',result)
    if not passed:raise RuntimeError('F2 fresh checkpoint evaluation differs; selected configuration remains frozen')


def fallback(mode):
    from backend.app.pipeline import checkpoints
    os.environ['DRUMSCRIBE_TRANSCRIBER']='original' if mode=='original' else 'finetuned'
    if mode=='missing':
        resolve=checkpoints.resolve
        def absent(config=None):
            config=dict(config or read(ROOT/'docs/runtime-config.json'))
            config['finetune_checkpoint']='var/models/finetune/absent-round04-verification'
            assert not (ROOT/config['finetune_checkpoint']).exists()
            return resolve(config)
        checkpoints.resolve=absent
    configure()
    from backend.app.pipeline.transcribe import transcribe, inference_signature
    from evaluation.cache import cache_directory
    manifest=read(ROOT/'evaluation/datasets/drums_only.json');item=manifest['tracks'][0]
    expected=read(cache_directory(manifest,'drums_only')/(item['id']+'.json'))
    assert_idle();raw=transcribe(ROOT/item['audio']);selected=checkpoints.resolve()
    result=dict(gate='PASS' if raw['events']==expected['events'] and selected['mode']=='original' else 'FAIL',
                check=mode,resolved=selected,real_model_inference=True,events=len(raw['events']),
                original_events_exact=raw['events']==expected['events'],inference=inference_signature(),
                config_scope='process environment original override' if mode=='original' else 'isolated process config points to genuinely absent weight directory; installed weights untouched')
    write(ROOT/f'docs/verification/round-04-fallback-{mode}.json',result)
    print(result,flush=True)
    if result['gate']!='PASS':raise RuntimeError('F3 original restoration verification failed')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('check',choices=('evaluation','original','missing'));a=p.parse_args()
    reproduce() if a.check=='evaluation' else fallback(a.check)
