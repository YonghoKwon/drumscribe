"""FIX-B 1: paired separation comparison, with frozen inputs and serial GPU."""
import hashlib
import json
from pathlib import Path
import sys
import time
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.transcribe import transcribe, inference_signature
from evaluation.cache import cache_directory
from evaluation.metrics.summary import event_counts, aggregate
from evaluation.velocity import recall_bands

OUT = runtime.VAR/'round02-fix/auto'
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest=read(runtime.ROOT/'evaluation/datasets/drums_only.json')
    rows=[]; before=[]; after=[]
    bins={k:Counter() for k in ('before','after')}
    for item in manifest['tracks']:
        original=read(cache_directory(manifest,'drums_only')/(item['id']+'.json'))
        source=runtime.VAR/'round02/routing'/item['id']/'drums.wav'
        assert source.is_file()
        target=OUT/(item['id']+'.json')
        sha=hashlib.sha256(source.read_bytes()).hexdigest()
        if target.exists():
            prediction=read(target)
            assert prediction['source_sha256']==sha and prediction['inference']==inference_signature()
        else:
            prediction=transcribe(source)
            prediction['source_sha256']=sha
            target.write_text(json.dumps(prediction,indent=2)+'\n',encoding='utf-8')
        reference=read(runtime.ROOT/item['reference'])
        old=event_counts(reference,original['events']); new=event_counts(reference,prediction['events'])
        before.append(old);after.append(new)
        for key,pred in [('before',original),('after',prediction)]:
            for band,c in recall_bands(reference,pred['events']).items():
                for field in ('tp','reference'): bins[key][band+'_'+field]+=c[field]
        rows.append({'id':item['id'],'before_seconds':original['elapsed_seconds'],
                     'after_transcription_seconds':prediction['elapsed_seconds']})
        print(item['id'],'done',flush=True)
    old=aggregate(before);new=aggregate(after)
    old['policy']=new['policy']='All reference velocities; unchanged same-class raw onset matching +/-50ms'
    # Fixed conservative alternative, declared before this comparison: only a
    # non-drum energy ratio <=0.01 is considered confidently drum-only.
    routing=read(runtime.ROOT/'docs/verification/round-02-auto.json')
    alternatives=[]
    for row in routing['rows']:
        selected='drums' if row['non_drum_energy_ratio']<=.01 else 'band'
        alternatives.append({'id':row['id'],'expected':row['expected'],'b_selected':selected,
                             'b_correct':selected==row['expected'],
                             'ratio':row['non_drum_energy_ratio']})
    drop=old['micro']['f1']-new['micro']['f1']
    choice='a' if drop<=.02 else ('b' if all(r['b_correct'] for r in alternatives) else 'neither')
    report={'before':old,'always_separate':new,'micro_f1_drop':drop,'chosen':choice,
            'b_confident_drums_max_ratio':.01,'b_correct':sum(r['b_correct'] for r in alternatives),
            'a_separation_coverage':30,'a_literal_type_accuracy':10,
            'timing_note':'Cached Demucs stems reused; transcription timings measured, original separation timings in round-02-auto run not recorded. Fresh timing probe follows.',
            'velocity':{k:{b:{'tp':v[b+'_tp'],'reference':v[b+'_reference'],'recall':v[b+'_tp']/v[b+'_reference']} for b in ('0~31','32~63','64~95','96~127')} for k,v in bins.items()},
            'rows':rows,'routing':alternatives}
    (runtime.ROOT/'docs/verification/round-02-fix-auto.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('CHOICE',choice,'drop',drop,'b_correct',report['b_correct'],flush=True)
if __name__=='__main__':main()
