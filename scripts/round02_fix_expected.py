"""Recompose frozen candidates for independent numeric and product parity checks."""
from collections import Counter
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.candidates import weak_onsets_only
from backend.app.pipeline.toms import centroids,reassign
from evaluation.metrics.summary import aggregate,event_counts
from evaluation.velocity import recall_bands

def read(p):return json.loads(p.read_text(encoding='utf-8'))
report={}
for name in ('drums_only','band_mix'):
    manifest=read(runtime.ROOT/f'evaluation/datasets/{name}.json')
    records=[];bins=Counter()
    for item in manifest['tracks']:
        data=read(runtime.VAR/f'round02/candidates/{name}'/(item['id']+'.json'))['events']
        events=weak_onsets_only(data['overlap'],data['weak'])
        source=runtime.ROOT/item['audio'] if name=='drums_only' else runtime.VAR/'evaluation'/manifest['cache_set']/item['id']/'drums.wav'
        events=reassign(events,centroids(source,events),'spectral_adaptive')
        target=runtime.VAR/f'round02-fix/expected/{name}'/(item['id']+'.json');target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(events)+'\n')
        refs=read(runtime.ROOT/item['reference']);records.append(event_counts(refs,events))
        for band,value in recall_bands(refs,events).items():
            for field in ('tp','reference'):bins[band+'_'+field]+=value[field]
    result=aggregate(records);result['policy']='All reference velocities; candidate recomposition, not fresh product inference'
    result['velocity']={band:{'tp':bins[band+'_tp'],'reference':bins[band+'_reference'],'recall':bins[band+'_tp']/bins[band+'_reference']} for band in ('0~31','32~63','64~95','96~127')}
    report[name]=result
    print(name,'micro',result['micro']['f1'],'detail',{k:v['f1'] for k,v in result['detail'].items()},'toms',{k:v['f1'] for k,v in result['individual_toms'].items()})
(runtime.ROOT/'docs/verification/round-02-fix-expected.json').write_text(json.dumps(report,indent=2)+'\n')
