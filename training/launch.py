"""Launch a durable Windows process with disk logs; never inherit session pipes."""
import argparse
import os
import subprocess
import sys
from datetime import datetime
from training.common import ROOT, write


def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('module');p.add_argument('args',nargs=argparse.REMAINDER)
    a=p.parse_args()
    logs=ROOT/'var/logs/finetune';logs.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now().strftime('%Y%m%d-%H%M%S')
    path=logs/f'{a.name}-{stamp}.log'
    argv=[sys.executable,'-u','-m',a.module,*a.args]
    with path.open('ab',buffering=0) as stream:
        child=subprocess.Popen(argv,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,
          env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'},
          creationflags=subprocess.DETACHED_PROCESS|subprocess.CREATE_NEW_PROCESS_GROUP)
    record=dict(pid=child.pid,argv=argv,log=path.relative_to(ROOT).as_posix(),started=datetime.now().isoformat())
    write(logs/f'{a.name}-process.json',record)
    print(record)


if __name__=='__main__': main()
