"""Internal-only8-way postprocessing comparison AFTER NLL checkpoint selection."""
import gc
import itertools
import math
import sys
from collections import defaultdict
from pathlib import Path
from training.common import ROOT, SOURCE, DATA, BASE, CONFIG, read, write, digest, assert_idle
from training.data import midi_events


def validation_inputs(rows):
    """Merge only adjacent admitted chunks; never evaluate uncertain windows."""
    from training.data import load_wave
    import soundfile as sf
    from training.common import order
    result=[]
    for track in rows:
        events=midi_events(ROOT/track['midi'],strict=False)
        allowed=track.get('allowed_chunks',range(math.ceil(track['duration']/2.56)))
        runs=[]
        for i in allowed:
            if runs and runs[-1][-1]+1==i:runs[-1].append(i)
            else:runs.append([i])
        for condition,path in [('original',track['audio']),*([('stem',track['stem'])] if track.get('stem') else [])]:
            for indices in runs:
                start=indices[0]*2.56;end=(indices[-1]+1)*2.56
                if any(start-2.56<=e['onset']<end for e in events if e['instrument']=='undocumented'):
                    raise RuntimeError('Internal validation clip is contaminated')
                target=DATA/'audio/internal-windows'/(order(path+':'+str(start)+':'+str(end))+'.wav')
                if not target.exists():
                    wave=load_wave(str(ROOT/path));target.parent.mkdir(parents=True,exist_ok=True)
                    sf.write(target,wave[round(start*24000):round(end*24000)].numpy(),24000,subtype='FLOAT')
                reference=[dict(onset=e['onset']-start,instrument=e['instrument'],velocity=e['velocity']) for e in events if start<=e['onset']<end]
                result.append(dict(track=track,audio=target,reference=reference,condition=condition,start=start))
    return result


def policy(weak,tom,hat):
    return dict(transcription_strategy='weak' if weak else 'overlap',secondary_hat_policy='onsets_only',
                tom_postprocess='spectral_adaptive' if tom else 'identity',hat_postprocess='sustain050' if hat else 'identity')


def aggregate_results(items):
    from evaluation.metrics.summary import aggregate
    result=aggregate([x['counts'] for x in items])
    result['policy']='All velocities, fixed raw onset +/-50ms one-to-one, internal validation only'
    bands={}
    for key in items[0]['velocity']:
        n=sum(x['velocity'][key]['reference'] for x in items);tp=sum(x['velocity'][key]['tp'] for x in items)
        bands[key]=dict(reference=n,tp=tp,recall=tp/n if n else None)
    result['velocity']=bands
    return result


def main():
    import numpy as np
    import soundfile as sf
    import torch
    from backend.app.pipeline.transcribe import normalize_peak
    from backend.app.pipeline.candidates import decoded,overlap_events,weak_events,weak_onsets_only
    from backend.app.pipeline.toms import reassign,centroids
    from backend.app.pipeline.details import reclassify_hats,hat_features
    from evaluation.metrics.summary import event_counts
    from evaluation.velocity import recall_bands
    from training.train import initialize
    handoff=read(ROOT/'var/logs/finetune/handoff.json')
    if not handoff['training_complete'] or not handoff['improved']:raise RuntimeError('No improved completed training checkpoint')
    best=ROOT/handoff['checkpoint']
    if digest(best/'model.safetensors')!=handoff['checkpoint_sha256']:raise RuntimeError('NLL-selected checkpoint changed')
    manifest=read(DATA/'downloads/prepared.json')
    rows=[t for t in manifest['tracks'] if t['partition']=='validation']
    if any(r['drummer']!='drummer3' or r['official_split']!='train' for r in rows):raise RuntimeError('Not fixed internal validation')
    cfg=read(CONFIG);configs=list(itertools.product((False,True),repeat=3))
    inputs=validation_inputs(rows)
    results={};sys.path.insert(0,str(SOURCE))
    from adt_transcriber import ADTTranscriber
    for mode,path in [('original',BASE),('finetuned',best)]:
        helper=initialize(cfg) if mode=='original' else ADTTranscriber.from_pretrained(str(path),device='cuda')
        # initialize() moves the model for training; inference also uses this device.
        helper.device=torch.device('cuda')
        weights_sha=digest(path/'model.safetensors')
        destination=ROOT/'var/models/finetune/internal'/weights_sha[:16];destination.mkdir(parents=True,exist_ok=True)
        collected=defaultdict(list)
        for index,item in enumerate(inputs):
                track=item['track'];reference=item['reference'];condition=item['condition']
                assert_idle();source=item['audio']
                key=digest(source);cache=destination/(key+'.json')
                if cache.exists():
                    raw=read(cache)
                    if raw['source_sha256']!=key or raw['weights_sha256']!=weights_sha:raise RuntimeError('Internal prediction cache mismatch')
                else:
                    samples,sr=sf.read(source,dtype='float32',always_2d=True)
                    wave=helper._prepare_waveform(torch.from_numpy(samples.mean(axis=1).copy()),sr)
                    wave=normalize_peak(wave)[0];duration=len(samples)/sr
                    primary=decoded(helper,wave,duration)
                    overlap=overlap_events(helper,wave,duration,primary)
                    weak=weak_onsets_only(overlap,weak_events(helper,wave,duration,overlap))
                    raw=dict(source_sha256=key,weights_sha256=weights_sha,overlap=overlap,weak=weak)
                    write(cache,raw)
                for weak,tom,hat in configs:
                    events=raw['weak' if weak else 'overlap']
                    if tom:events=reassign(events,centroids(source,events),'spectral_adaptive')
                    if hat:events=reclassify_hats(events,'sustain050',features=hat_features(source,events))
                    name=f'w{int(weak)}t{int(tom)}h{int(hat)}'
                    collected[name].append(dict(counts=event_counts(reference,events),velocity=recall_bands(reference,events)))
                print('Internal only',mode,index+1,len(inputs),condition,track['performance'],flush=True)
        results[mode]={name:aggregate_results(values) for name,values in collected.items()}
        del helper;gc.collect();torch.cuda.empty_cache()
    def ranking(name):
        values=results['finetuned'][name]
        detail=[v['f1'] for group in ('detail','individual_toms') for v in values[group].values() if v['reference']>0]
        return values['micro']['f1'],sum(detail)/len(detail),name.count('1')
    chosen=max(results['finetuned'],key=ranking)
    flags=tuple(c=='1' for c in chosen[1::2])
    selected=dict(checkpoint=handoff['checkpoint'],weights_sha256=handoff['checkpoint_sha256'],postprocessing=policy(*flags),
                  choice=chosen,manifest_sha256=digest(ROOT/'training/manifest.json'),
                  selection='one checkpoint fixed by lowest internal NLL; postprocessing by internal basic micro, then supported detail macro, then original enabled policies on ties',
                  final_evaluation_not_accessed=True)
    report=dict(original_nll=handoff['original_internal_nll'],best_nll=handoff['best_internal_nll'],candidates=results,
                original=results['original']['w1t1h1'],finetuned=results['finetuned'][chosen],selected=selected,
                evaluation_performance_overlap=0,user_material_used=False,inputs=len(inputs))
    write(ROOT/'docs/verification/round-04-internal.json',report)
    write(ROOT/'training/selection.json',selected)
    print('COMMIT AND PUSH training/selection.json and internal report BEFORE ANY frozen/real evaluation',selected,flush=True)


if __name__=='__main__':main()
