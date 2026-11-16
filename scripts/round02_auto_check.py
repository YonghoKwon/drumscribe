"""Measure the frozen energy routing rule, GPU serial, on all 30 inputs."""
import json,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.separate import separate
rows=[]
for name,expected in (('drums_only','drums'),('band_mix','band')):
    manifest=json.loads((runtime.ROOT/f'evaluation/datasets/{name}.json').read_text())
    for item in manifest['tracks']:
        target=runtime.VAR/'round02/routing'/item['id']
        _,evidence=separate(runtime.ROOT/item['audio'],target,return_evidence=True)
        rows.append({'set':name,'id':item['id'],'expected':expected,**evidence,'correct':evidence['selected_mode']==expected})
        print(name,item['id'],evidence['non_drum_energy_ratio'],evidence['selected_mode'],flush=True)
for level in (1,2):
    # Reuse the actual auto-mode API decision, not a manual band inference.
    data=json.loads((runtime.VAR/f'real/shutdown/lv{level}/final/result.json').read_text())
    evidence=data['state']['mode_decision']
    selected=data['state']['selected_mode']
    rows.append({'set':'real','id':f'lv{level}','expected':'band',**evidence,'correct':selected=='band'})
result={'threshold':.20,'correct':sum(r['correct'] for r in rows),'total':len(rows),'rows':rows,'gate':'PASS' if all(r['correct'] for r in rows) else 'FAIL'}
(runtime.ROOT/'docs/verification/round-02-auto.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result),flush=True)
sys.exit(0 if result['gate']=='PASS' else 1)
