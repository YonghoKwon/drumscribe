"""Tom candidate selection/confirmation on frozen original and G8 manifests."""
from collections import Counter,defaultdict
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.toms import TOMS,centroids,reassign
from backend.app.pipeline.candidates import prepared,decoded,overlap_events,weak_events,weak_onsets_only
from evaluation.metrics.onsets import counts,scores,total
from round02_candidates import half
from round02_fix_metrics import exact_confusion

NAMES=('identity','spectral3','spectral_adaptive','primary')
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def data_for(name,manifest,item,cache_only=False):
    source=runtime.ROOT/item['audio']
    if name=='band_mix':source=runtime.VAR/'evaluation'/manifest['cache_set']/item['id']/'drums.wav'
    cached=runtime.VAR/f'round02/candidates/{name}'/(item['id']+'.json')
    if cached.exists():data=read(cached)['events']
    else:
        cached=runtime.VAR/'round02-fix/tom-extra'/(item['id']+'.json')
        if cached.exists():data=read(cached)
        else:
            if cache_only:raise RuntimeError('Missing frozen tom candidate cache')
            model,wave,duration=prepared(source)
            primary=decoded(model,wave,duration)
            overlap=overlap_events(model,wave,duration,primary)
            data={'peak08':primary,'overlap':overlap,'weak':weak_events(model,wave,duration,overlap)}
            cached.parent.mkdir(parents=True,exist_ok=True)
            cached.write_text(json.dumps(data,indent=2)+'\n')
    return source,data

def main(side,cache_only=False):
    by={k:[] for k in NAMES};groups={k:[] for k in NAMES};matrices={k:defaultdict(Counter) for k in NAMES}
    per_set={k:defaultdict(lambda:defaultdict(Counter)) for k in NAMES}
    rows=[]
    for name in ('drums_only','band_mix'):
        manifest=read(runtime.ROOT/f'evaluation/datasets/{"drums_only_g8" if name=="drums_only" else name}.json')
        for index,item in enumerate(manifest['tracks']):
            if half(item)!=side:continue
            source,data=data_for(name,manifest,item,cache_only)
            events=weak_onsets_only(data['overlap'],data['weak'])
            features=centroids(source,events)
            variants={k:reassign(events,features,k) for k in NAMES[:3]}
            variants['primary']=[e for e in events if e['instrument'] not in TOMS]+[e for e in data['peak08'] if e['instrument'] in TOMS]
            refs=read(runtime.ROOT/item['reference'])
            for key,pred in variants.items():
                by[key].append({label:counts([e['onset'] for e in refs if e['instrument']==label],[e['onset'] for e in pred if e['instrument']==label]) for label in TOMS})
                groups[key].append(counts([e['onset'] for e in refs if e['instrument'] in TOMS],[e['onset'] for e in pred if e['instrument'] in TOMS]))
                for r,columns in exact_confusion(refs,pred).items():
                    if r in TOMS:
                        matrices[key][r].update(columns)
                        category='g8_supplement' if name=='drums_only' and index>=20 else name
                        per_set[key][category][r].update(columns)
            rows.append({'id':item['id'],'set':name,'tom_attacks':len(features)})
            print(side,name,item['id'],len(features),flush=True)
    result={k:{'individual':{label:scores(total(t[label] for t in v)) for label in TOMS},'grouped':scores(total(groups[k]))} for k,v in by.items()}
    for key,v in result.items():
        v['mean_f1']=sum(s['f1'] for s in v['individual'].values())/3
        v['confusion']={r:dict(c) for r,c in matrices[key].items()}
        v['confusion_by_set']={name:{r:dict(c) for r,c in matrix.items()} for name,matrix in per_set[key].items()}
    eligible=[k for k in NAMES if result[k]['grouped']['f1']>=result['identity']['grouped']['f1']-1e-12]
    chosen=max(eligible,key=lambda k:result[k]['mean_f1']) if side=='selection' else read(runtime.ROOT/'docs/verification/round-02-fix-toms-selection.json')['chosen']
    report={'half':side,'chosen':chosen,'candidates':result,'rows':rows,'diagnostic_policy':'Reserve exact-class +/-50ms matches then chronological cross-class residuals; counts are diagnostic, no scored matching changes'}
    (runtime.ROOT/f'docs/verification/round-02-fix-toms-{side}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('CHOSEN',chosen,{k:{x:round(s['f1'],6) for x,s in v['individual'].items()} for k,v in result.items()},flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('side',choices=['selection','holdout']);p.add_argument('--cache-only',action='store_true');a=p.parse_args();main(a.side,a.cache_only)
