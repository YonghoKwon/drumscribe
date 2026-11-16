"""Serialize product inference, G8, notation and real model tests; record failures."""
from datetime import datetime
import json,os,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
out=runtime.VAR/'logs/round02-fix';out.mkdir(parents=True,exist_ok=True)
tasks=[('G3',['-m','evaluation.run','--set','drums_only']),('G4',['-m','evaluation.run','--set','band_mix']),
       ('G8',['-m','evaluation.g8']),('G7',['-m','evaluation.run','--set','drums_only','--detail','--cache-only']),
       ('G5-drums',['scripts/render_evaluation.py','drums_only']),('G5-band',['scripts/render_evaluation.py','band_mix']),
       ('G1-G6',['-m','pytest','-q','--basetemp=var/tmp/round02-fix-full'])]
rows=[]
for name,args in tasks:
    start=time.perf_counter();log=out/(name+'-'+datetime.now().strftime('%H%M%S')+'.log')
    with log.open('wb') as stream:
        done=subprocess.run([sys.executable,*args],stdout=stream,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1'})
    rows.append({'name':name,'argv':args,'exit_code':done.returncode,'seconds':time.perf_counter()-start,'log':log.relative_to(runtime.ROOT).as_posix()})
    (runtime.ROOT/'docs/verification/round-02-fix-commands.json').write_text(json.dumps(rows,indent=2)+'\n')
    print(rows[-1],flush=True)
    if 'Traceback (most recent call last)' in log.read_text(encoding='utf-8',errors='replace') or (done.returncode and name not in ('G3','G4','G7','G8')):raise SystemExit(done.returncode or 1)
