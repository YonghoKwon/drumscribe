"""Independent recomposition vs actual product and all-velocity diagnostics."""
from collections import Counter
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import ROOT,read,write
from evaluation.cache import cache_directory
from evaluation.velocity import recall_bands
from scripts.round03_candidates import baseline_directory
from backend.app.pipeline.details import reclassify_hats,hat_features

rows=[];velocity={}
for name in ('drums_only','band_mix'):
    original=read(ROOT/f'evaluation/datasets/{name}.json')
    manifest=read(ROOT/'evaluation/datasets/drums_only_g8.json') if name=='drums_only' else original
    bins={key:Counter() for key in ('before','after')}
    for i,item in enumerate(manifest['tracks']):
        m=original if i<len(original['tracks']) else manifest
        cset=name if i<len(original['tracks']) else 'drums_only_g8'
        old_folder=baseline_directory(m,cset);new_folder=cache_directory(m,cset)
        old=read(old_folder/(item['id']+'.json'));new=read(new_folder/(item['id']+'.json'))
        source=ROOT/item['audio']
        if name=='band_mix':
            source=old_folder/item['id']/'drums.wav'
            if not source.exists():source=ROOT/'var/evaluation'/m['cache_set']/item['id']/'drums.wav'
        expected=reclassify_hats(old['events'],'sustain050',features=hat_features(source,old['events']))
        equal=expected==new['events']
        assert equal,'Product differs from selected independent candidate: '+item['id']
        rows.append(dict(set=name,id=item['id'],exact_events_match=equal,
                         events=len(expected),labels_changed=sum(a['instrument']!=b['instrument'] for a,b in zip(old['events'],expected))))
        if i<len(original['tracks']):
            refs=read(ROOT/item['reference'])
            for key,data in [('before',old),('after',new)]:
                for band,value in recall_bands(refs,data['events']).items():
                    for field in ('tp','reference'):bins[key][band+'_'+field]+=value[field]
    velocity[name]={key:{band:dict(tp=values[band+'_tp'],reference=values[band+'_reference'],recall=values[band+'_tp']/values[band+'_reference']) for band in ('0~31','32~63','64~95','96~127')} for key,values in bins.items()}
for song in ('shutdown','cheongrok'):
    base=ROOT/'var/real'/song
    for level in (1,2):
        old=read(base/f'lv{level}/{"fix-final" if song=="shutdown" else "baseline"}/result.json')
        new=read(base/f'lv{level}/round03-final/result.json')
        source=base/f'{"api-fix" if song=="shutdown" else "baseline-api"}/jobs'/old['state']['id']/'separated/drums.wav'
        expected=reclassify_hats(old['raw']['events'],'sustain050',features=hat_features(source,old['raw']['events']))
        assert expected==new['raw']['events'],'Actual real product differs from frozen candidate'
        rows.append(dict(set='real',id=f'{song}-lv{level}',exact_events_match=True,events=len(expected),
                         labels_changed=sum(a['instrument']!=b['instrument'] for a,b in zip(old['raw']['events'],expected))))
write(ROOT/'docs/verification/round-03-parity.json',dict(policy='Exact full event dictionaries, not just aggregate F1; all velocities. Product is actual fresh inference/API.',matches=len(rows),rows=rows,velocity=velocity))
print('Exact candidate/product parity',len(rows),'/',len(rows));print(velocity)
