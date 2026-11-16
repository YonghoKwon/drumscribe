"""Fresh serial Demucs timing on the same frozen 30 inputs."""
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.separate import separate

out=runtime.VAR/'round02-fix/timing';out.mkdir(parents=True,exist_ok=True)
rows=[]
for name in ('drums_only','band_mix','real'):
    if name=='real':
        items=[{'id':f'lv{i}','audio':f'var/real/shutdown/lv{i}.wav'} for i in (1,2)]
    else:
        items=json.loads((runtime.ROOT/f'evaluation/datasets/{name}.json').read_text())['tracks']
    for item in items:
        target=(runtime.VAR/'real/fix-timing'/item['id']) if name=='real' else out/item['id']
        start=time.perf_counter()
        _,evidence=separate(runtime.ROOT/item['audio'],target,return_evidence=True)
        rows.append({'set':name,'id':item['id'],'separation_seconds':time.perf_counter()-start,**evidence})
        print(name,item['id'],rows[-1]['separation_seconds'],flush=True)
(runtime.ROOT/'docs/verification/round-02-fix-routing-timing.json').write_text(json.dumps(rows,indent=2)+'\n')
