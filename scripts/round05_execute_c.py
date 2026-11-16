"""Run frozen C tasks in one serial process with repository-local UTF-8 logs."""
import os
import subprocess
import sys
import time
from training.common import ROOT,read,write
from scripts.round05_workflow import barrier,LEDGER,status,REPORT
from scripts.round05_progress import update


def main():
    barrier();logs=ROOT/'var/logs/round05';logs.mkdir(parents=True,exist_ok=True)
    commands=[('benchmark','scripts.round05_confirmation','benchmark'),
              ('public','scripts.round05_confirmation','public'),
              ('real','scripts.round05_confirmation','real'),
              ('adoption','scripts.round05_confirmation','adoption'),
              ('product','scripts.round05_checks','product')]
    ledger=[]
    for name,module,stage in commands:
        update('C',f'동결 구성 C/{name} 실행. 로그 var/logs/round05/{name}.log. 확인 후 재선택 금지.',evaluated=read(LEDGER).get('pichailban_evaluated',False))
        started=time.perf_counter()
        with (logs/(name+'.log')).open('wb') as log:
            done=subprocess.run([sys.executable,'-u','-m',module,stage],stdout=log,stderr=subprocess.STDOUT,
                env={**os.environ,'PYTHONUTF8':'1'})
        ledger.append(dict(name=name,exit_code=done.returncode,seconds=time.perf_counter()-started))
        write(REPORT/'round-05-c-commands.json',ledger)
        print(name,'exit',done.returncode,flush=True)
        if done.returncode:raise SystemExit(done.returncode)
    status(stage='C_complete')


if __name__=='__main__':main()
