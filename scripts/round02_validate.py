"""Run GPU work and the full suite serially; keep genuine failed gate exits."""
import json,os,subprocess,sys,time
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.app import runtime
logs=runtime.VAR/'logs/round02'
logs.mkdir(parents=True,exist_ok=True)
commands=[]
attempt=datetime.now().strftime('%H%M%S')
tasks=[('G3',['-m','evaluation.run','--set','drums_only']),
       ('G4',['-m','evaluation.run','--set','band_mix']),
       ('G7',['-m','evaluation.run','--set','drums_only','--detail']),
       ('G5-drums',['scripts/render_evaluation.py','drums_only']),
       ('G5-band',['scripts/render_evaluation.py','band_mix']),
       ('G1-G6',['-m','pytest','-q','--basetemp=var/tmp/round02-full'])]
for name,args in tasks:
    started=time.perf_counter()
    log=logs/(name+'-'+attempt+'.log')
    with log.open('wb') as stream:
        result=subprocess.run([sys.executable,*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1'})
    row={'name':name,'argv':[sys.executable,*args],'exit_code':result.returncode,'seconds':time.perf_counter()-started,'log':str(log.relative_to(ROOT))}
    commands.append(row)
    (ROOT/'docs/verification/round-02-commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    print(json.dumps(row),flush=True)
    if 'Traceback (most recent call last)' in log.read_text(encoding='utf-8',errors='replace'):
        raise SystemExit(result.returncode or 1)
    if result.returncode and name not in ('G3','G4','G7'):
        raise SystemExit(result.returncode)
