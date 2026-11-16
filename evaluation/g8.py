"""G8 only: augmented reference-count coverage; original G3/G7 set stays intact."""
import hashlib,json,subprocess,sys
from pathlib import Path
from collections import Counter,defaultdict
from backend.app import runtime
from backend.app.pipeline.transcribe import transcribe,inference_signature,PREPROCESSING
from backend.app.pipeline.toms import TOMS
from evaluation.cache import cache_directory
from evaluation.integrity import reference_hash_matches
from evaluation.metrics.onsets import counts,scores,total
from scripts.round02_fix_metrics import exact_confusion

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def evaluate(output_path=None):
    path=runtime.ROOT/'evaluation/datasets/drums_only_g8.json'
    manifest=read(path);original=read(runtime.ROOT/'evaluation/datasets/drums_only.json')
    assert manifest['tracks'][:len(original['tracks'])]==original['tracks'],'Original20 changed'
    frozen=['evaluation/datasets/drums_only_g8.json',*(t['reference'] for t in manifest['tracks'])]
    subprocess.run(['git','ls-files','--error-unmatch','--',*frozen],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','diff','--quiet','HEAD','--',*frozen],check=True)
    after={k:[] for k in TOMS};before={k:[] for k in TOMS};matrix=defaultdict(Counter)
    for index,item in enumerate(manifest['tracks']):
        source=runtime.ROOT/item['audio']
        assert hashlib.sha256(source.read_bytes()).hexdigest()==item['audio_sha256']
        assert reference_hash_matches(runtime.ROOT/item['reference'],item['reference_sha256'])
        selected_manifest=original if index<len(original['tracks']) else manifest
        output=cache_directory(selected_manifest,'drums_only' if index<len(original['tracks']) else 'drums_only_g8')
        output.mkdir(parents=True,exist_ok=True);cache=output/(item['id']+'.json')
        if cache.exists():
            pred=read(cache)
            assert pred['audio_sha256']==item['audio_sha256'] and pred['inference']==inference_signature() and pred['preprocessing']==PREPROCESSING
        else:
            pred=transcribe(source);pred['audio_sha256']=item['audio_sha256']
            cache.write_text(json.dumps(pred,indent=2)+'\n',encoding='utf-8')
        baseline=(runtime.VAR/'round02/candidates/drums_only'/(item['id']+'.json'))
        old=read(baseline)['events']['weak'] if baseline.exists() else read(runtime.VAR/'round02-fix/tom-extra'/(item['id']+'.json'))['weak']
        refs=read(runtime.ROOT/item['reference'])
        for label in TOMS:
            rr=[e['onset'] for e in refs if e['instrument']==label]
            before[label].append(counts(rr,[e['onset'] for e in old if e['instrument']==label]))
            after[label].append(counts(rr,[e['onset'] for e in pred['events'] if e['instrument']==label]))
        for r,columns in exact_confusion(refs,pred['events']).items():
            if r in TOMS:matrix[r].update(columns)
        print(item['id'],'G8 measured',flush=True)
    result={'tracks':len(manifest['tracks']),'original_tracks_unchanged':True,'inference':inference_signature(),
            'before':{k:scores(total(v)) for k,v in before.items()},'after':{k:scores(total(v)) for k,v in after.items()},
            'confusion':{r:dict(c) for r,c in matrix.items()},'threshold_f1':.60,'minimum_reference':30,'tolerance_seconds':.05}
    result['gate']='PASS' if all(s['reference']>=30 and s['f1']>=.60 for s in result['after'].values()) else 'FAIL'
    output_path=Path(output_path) if output_path else runtime.ROOT/'docs/verification/round-02-fix-g8.json'
    output_path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2),flush=True)
    return result
if __name__=='__main__':
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',help='Aggregate report destination; does not change G8 scoring')
    args=parser.parse_args()
    sys.exit(0 if evaluate(args.output)['gate']=='PASS' else 1)
