"""Serial candidate measurements on REVIEW-B's unchanged performance split."""
import argparse,hashlib,json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.candidates import prepared, overlap_events, weak_events, hybrid_events
from evaluation.cache import cache_directory
from evaluation.metrics.onsets import counts,scores,total
from backend.app.notation.instruments import group
from backend.app.pipeline.transcribe import PREPROCESSING

OUT=runtime.VAR/'round02/candidates'
NAMES=['peak08','overlap','weak','hybrid','overlap_hybrid']
def half(item):return 'holdout' if int(hashlib.sha256(item['performance'].encode()).hexdigest(),16)%2 else 'selection'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def baseline_directory(manifest):
    key={'model':'adt-str 1.0.0','variant':'setting-tau-0.8','preprocessing':PREPROCESSING}
    fingerprint=hashlib.sha256(json.dumps(key,sort_keys=True).encode()).hexdigest()[:16]
    return runtime.VAR/'evaluation'/manifest['cache_set']/fingerprint

def run(which):
    rows=[]
    for name in ('drums_only','band_mix'):
        manifest=read(runtime.ROOT/f'evaluation/datasets/{name}.json')
        for item in manifest['tracks']:
            if half(item)!=which:continue
            baseline=read(baseline_directory(manifest)/(item['id']+'.json'))
            source=runtime.ROOT/item['audio']
            assert digest(source)==item['audio_sha256']
            if name=='band_mix':source=runtime.VAR/'evaluation'/manifest['cache_set']/item['id']/'drums.wav'
            dest=OUT/name
            dest.mkdir(parents=True,exist_ok=True)
            target=dest/(item['id']+'.json')
            if target.exists():
                result=read(target)
                assert result['source_sha256']==digest(source)
            else:
                started=time.perf_counter()
                transcriber,wave,duration=prepared(source)
                primary=baseline['events']
                overlap=overlap_events(transcriber,wave,duration,primary)
                weak=weak_events(transcriber,wave,duration,overlap)
                cached=read(runtime.VAR/f'review-b/adtof/{name}'/(item['id']+'.json'))
                assert cached['input_sha256']==digest(source)
                adtof=cached['events']
                result={'source_sha256':digest(source),'audio_sha256':item['audio_sha256'],'seconds':time.perf_counter()-started,
                        'events':dict(zip(NAMES,[primary,overlap,weak,hybrid_events(primary,adtof),hybrid_events(overlap,adtof)]))}
                target.write_text(json.dumps(result,indent=2)+'\n')
            reference=read(runtime.ROOT/item['reference'])
            measurements={candidate:{label:counts([e['onset'] for e in reference if group(e['instrument'])==label],[e['onset'] for e in result['events'][candidate] if group(e['instrument'])==label]) for label in ('kick','snare','hat')} for candidate in NAMES}
            rows.append({'set':name,'id':item['id'],'half':which,'counts':measurements,'seconds':result['seconds']})
            print(which,name,item['id'],{c:round(scores(total(v.values()))['f1'],6) for c,v in measurements.items()},flush=True)
    summary={c:scores(total(k for row in rows for k in row['counts'][c].values())) for c in NAMES}
    report={'half':which,'summary':summary,'rows':rows,'chosen':max(NAMES,key=lambda c:summary[c]['f1'])}
    (runtime.ROOT/f'docs/verification/round-02-candidates-{which}.json').write_text(json.dumps(report,indent=2)+'\n')
    print('CHOSEN',report['chosen'],json.dumps(summary),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('half',choices=['selection','holdout']);run(p.parse_args().half)
