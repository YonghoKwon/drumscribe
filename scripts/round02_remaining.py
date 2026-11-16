"""Finish ROUND-02 verification serially, preserving failed R5 as exit 1."""
import json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
tasks=[('R5','scripts/round02_auto_check.py',[]),
       ('real-band-fallback','var/real/acceptance.py',['band']),
       ('real-auto-metrics','var/real/measure.py',['final']),
       ('real-band-metrics','var/real/measure.py',['band-fallback']),
       ('G2-browser','scripts/round02_browser_smoke.py',[]),
       ('real-compare-auto','var/real/compare.py',[]),
       ('real-compare-band','var/real/compare.py',['band-fallback']),
       ('protections','var/real/protect.py',[]),
       ('numeric-report','scripts/round02_summarize.py',[])]
rows=[]
for name,script,args in tasks:
    directory=ROOT/('var/real/shutdown' if script.startswith('var/real') else 'var/logs/round02')
    log=directory/(name+'.log')
    started=time.perf_counter()
    with log.open('wb') as stream:
        result=subprocess.run([sys.executable,script,*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONUTF8':'1'})
    row={'name':name,'argv':[sys.executable,script,*args],'seconds':time.perf_counter()-started,'exit_code':result.returncode,'log':str(log.relative_to(ROOT))}
    rows.append(row)
    (ROOT/'docs/verification/round-02-remaining-commands.json').write_text(json.dumps(rows,indent=2)+'\n')
    print(json.dumps(row),flush=True)
    if result.returncode and not(name=='R5' and result.returncode==1):
        raise SystemExit(result.returncode)
