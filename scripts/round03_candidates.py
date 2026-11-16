"""Selection then one frozen confirmation; only aggregates are committed."""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import ROOT,read,write,assess,digest
from evaluation.cache import cache_directory
from evaluation.metrics.summary import event_counts,aggregate
from backend.app.pipeline.details import HAT_METHODS,hat_features,reclassify_hats,clean_toms
from backend.app.pipeline.toms import TOMS
from backend.app.notation.instruments import ADT_PITCH,G7
from scripts.round02_candidates import half

TOM_METHODS=('spectral_adaptive','identity','clean_centroid','clean_peak')

def baseline_directory(manifest,set_name):
    from backend.app.pipeline.transcribe import inference_signature,PREPROCESSING
    signature=inference_signature()
    signature.pop('hat_postprocess',None)
    key=dict(model='adt-str 1.0.0',variant='setting-tau-0.8',preprocessing=PREPROCESSING,inference=signature)
    fingerprint=hashlib.sha256(json.dumps(key,sort_keys=True).encode()).hexdigest()[:16]
    return ROOT/'var/evaluation'/manifest.get('cache_set',set_name)/fingerprint

def original_toms(events):
    return [{**e,'instrument':ADT_PITCH[e['model_pitch']]} if e['instrument'] in TOMS else dict(e) for e in events]

def inputs(side):
    """Never open confirmation predictions during selection."""
    rows=[]
    for name in ('drums_only','band_mix'):
        manifest=read(ROOT/f'evaluation/datasets/{name}.json')
        extended=read(ROOT/'evaluation/datasets/drums_only_g8.json') if name=='drums_only' else manifest
        for index,item in enumerate(extended['tracks']):
            if half(item)!=side:continue
            m=manifest if index<len(manifest['tracks']) else extended
            cset=name if index<len(manifest['tracks']) else 'drums_only_g8'
            path=baseline_directory(m,cset)/(item['id']+'.json')
            data=read(path)
            assert data['audio_sha256']==item['audio_sha256']
            source=ROOT/item['audio']
            if name=='band_mix':
                source=path.parent/item['id']/'drums.wav'
                if not source.exists():source=ROOT/'var/evaluation'/manifest['cache_set']/item['id']/'drums.wav'
            primary_path=ROOT/f'var/round02/candidates/{name}'/(item['id']+'.json')
            if primary_path.exists():primary=read(primary_path)['events']['peak08']
            else:primary=read(ROOT/'var/round02-fix/tom-extra'/(item['id']+'.json'))['peak08']
            rows.append(dict(id=item['id'],set=name,original=index<len(manifest['tracks']),source=source,
                             raw=data,primary=primary,reference=read(ROOT/item['reference'])))
    for song in ('shutdown','cheongrok'):
        level=1 if side=='selection' else 2
        base=ROOT/'var/real'/song
        data=read(base/f'lv{level}/{"fix-final" if song=="shutdown" else "baseline"}/result.json')
        source=base/f'{"api-fix" if song=="shutdown" else "baseline-api"}/jobs'/data['state']['id']/'separated/drums.wav'
        primary_path=base/f'lv{level}/round03-primary.json'
        if not primary_path.exists():
            from backend.app.pipeline.transcribe import transcribe
            write(primary_path,transcribe(source,strategy='peak08'))
        rows.append(dict(id=f'{song}-lv{level}',set='real',song=song,source=source,raw=data['raw'],
                         primary=read(primary_path)['events'],reference=read(base/f'lv{level}.reference.json')))
    return rows

def summarize(rows,predictions):
    public=defaultdict(list);real={}
    for row,pred in zip(rows,predictions):
        if row['set']=='real':
            real[row['id']]=assess(row['reference'],{**row['raw'],'events':pred})
        else:
            item=event_counts(row['reference'],pred)
            if row['original']:public[row['set']].append(item)
            if row['set']=='drums_only':public['g8'].append(item)
    result={name:aggregate(values) for name,values in public.items()}
    for value in result.values():value['policy']='All velocities; unchanged same-class raw +/-50ms one-to-one'
    result['real']=real
    vector={}
    for name in ('drums_only','band_mix'):
        vector[name+'.micro']=result[name]['micro']['f1']
    for k in G7:vector['G7.'+k]=result['drums_only']['detail'][k]['f1']
    for k in TOMS:vector['G8.'+k]=result['g8']['individual_toms'][k]['f1']
    for name,value in real.items():
        for k,m in value['grid_f1'].items():
            if m['reference'] and m['f1'] is not None:vector[name+'.'+k]=m['f1']
    objective=[result['drums_only']['detail'][k]['f1'] for k in G7]
    objective += [result['g8']['individual_toms'][k]['f1'] for k in TOMS]
    objective += [m['f1'] for value in real.values() for m in value['grid_f1'].values() if m['reference'] and m['f1'] is not None]
    result.update(vector=vector,objective=sum(objective)/len(objective))
    return result

def run(side):
    rows=inputs(side)
    baseline=[row['raw']['events'] for row in rows]
    base=summarize(rows,baseline)
    if side=='selection':
        variants={method:[] for method in HAT_METHODS}
        for row in rows:
            features=hat_features(row['source'],row['raw']['events'])
            for method in HAT_METHODS:
                variants[method].append(reclassify_hats(row['raw']['events'],method,primary=row['primary'],features=features))
        hats={name:summarize(rows,preds) for name,preds in variants.items()}
        eligible=[name for name,v in hats.items() if all(v['vector'][k]>=x-1e-12 for k,x in base['vector'].items())]
        chosen_hat=max(eligible,key=lambda name:hats[name]['objective'])
        tom_variants={method:[] for method in TOM_METHODS}
        for row,pred in zip(rows,variants[chosen_hat]):
            original=original_toms(pred)
            for method in TOM_METHODS:tom_variants[method].append(clean_toms(row['source'],original,method))
        toms={name:summarize(rows,preds) for name,preds in tom_variants.items()}
        eligible_tom=[name for name,v in toms.items() if all(v['vector'][k]>=x-1e-12 for k,x in base['vector'].items())]
        # The baseline tom path must exactly reproduce the previously frozen baseline.
        assert all(a==b for a,b in zip(tom_variants['spectral_adaptive'],variants[chosen_hat]))
        chosen_tom=max(eligible_tom,key=lambda name:toms[name]['objective'])
        chosen=dict(hats=chosen_hat,toms=chosen_tom)
        report=dict(side=side,baseline=base,hat_candidates=hats,tom_candidates=toms,
                    eligible_hats=eligible,eligible_toms=eligible_tom,chosen=chosen,
                    selected=toms[chosen_tom],confirmation_seen=False)
    else:
        chosen=read(ROOT/'docs/verification/round-03-selection.json')['chosen']
        predictions=[]
        for row in rows:
            features=hat_features(row['source'],row['raw']['events']) if chosen['hats'].startswith('sustain') or chosen['hats']=='pedal_closed' else None
            events=reclassify_hats(row['raw']['events'],chosen['hats'],primary=row['primary'],features=features)
            predictions.append(clean_toms(row['source'],original_toms(events),chosen['toms']))
        report=dict(side=side,baseline=base,chosen=chosen,selected=summarize(rows,predictions),reselected=False)
    report['rows']=[dict(id=r['id'],set=r['set'],source_sha256=digest(r['source'])) for r in rows]
    write(ROOT/f'docs/verification/round-03-{side}.json',report)
    print(side,'CHOSEN',report['chosen'],flush=True)
    if side=='selection':
        for group in ('hat_candidates','tom_candidates'):
            for name,v in report[group].items():
                worse={k:round(v['vector'][k]-x,6) for k,x in base['vector'].items() if v['vector'][k]<x-1e-12}
                print(group,name,round(v['objective'],6),'regressions',worse,flush=True)
    print('before',base['vector'],'after',report['selected']['vector'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('side',choices=['selection','holdout']);run(p.parse_args().side)
