"""Ablate cached original/overlap/weak on the unchanged REVIEW-B split."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.candidates import restore_details,weak_onsets_only
from backend.app.notation.instruments import BASIC
from evaluation.metrics.summary import event_counts,aggregate
from evaluation.metrics.onsets import scores,total,counts
from round02_candidates import half

NAMES=('peak08','overlap','weak','kit_primary','restored','weak_onsets')
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def candidates(data):
    return {**{k:data[k] for k in NAMES[:3]},
            'kit_primary':restore_details(data['peak08'],data['weak'],hats=False),
            'restored':restore_details(data['peak08'],data['weak']),
            'weak_onsets':weak_onsets_only(data['overlap'],data['weak'])}
def main(side):
    collected={k:[] for k in NAMES}; rows=[]
    for name in ('drums_only','band_mix'):
        manifest=read(runtime.ROOT/f'evaluation/datasets/{name}.json')
        for item in manifest['tracks']:
            if half(item)!=side:continue
            reference=read(runtime.ROOT/item['reference'])
            data=read(runtime.VAR/f'round02/candidates/{name}'/(item['id']+'.json'))
            events=candidates(data['events'])
            for key,pred in events.items():
                collected[key].append(event_counts(reference,pred))
            rows.append({'set':name,'id':item['id']})
    result={k:aggregate(v) for k,v in collected.items()}
    for k,v in result.items():
        v['policy']='All reference velocities; fixed raw +/-50ms matching'
        v['detail_objective']=scores(total(v['detail'][label] for label in ('open_hat','tom')))['f1']
    eligible=[k for k in NAMES if result[k]['micro']['f1']>=result['weak']['micro']['f1']-1e-12]
    chosen=(max(eligible,key=lambda k:result[k]['detail_objective']) if side=='selection'
            else read(runtime.ROOT/'docs/verification/round-02-fix-ablation-selection.json')['chosen'])
    report={'half':side,'candidates':result,'chosen':chosen,'rows':rows,
            'rule':'Retain weak pooled 3-class micro-F1 without loss; maximize pooled open_hat+tom F1; ties use listed order. Selection only; holdout never reselects.'}
    (runtime.ROOT/f'docs/verification/round-02-fix-ablation-{side}.json').write_text(json.dumps(report,indent=2)+'\n')
    for k,v in result.items():print(k,'micro',v['micro']['f1'],'open',v['detail']['open_hat']['f1'],'tom',v['detail']['tom']['f1'])
    print('CHOSEN',chosen)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('side',choices=['selection','holdout']);main(p.parse_args().side)
