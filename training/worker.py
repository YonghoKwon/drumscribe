"""WMI-created worker with no Codex Job inheritance and durable redirected logs."""
import argparse
import ctypes
import os
import runpy
import sys
import traceback
from datetime import datetime
from training.common import ROOT, write


def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('module');p.add_argument('args',nargs=argparse.REMAINDER)
    a=p.parse_args();logs=ROOT/'var/logs/finetune';logs.mkdir(parents=True,exist_ok=True)
    log=logs/f'{a.name}-{datetime.now():%Y%m%d-%H%M%S}.log'
    stream=log.open('a',encoding='utf-8',buffering=1)
    os.dup2(stream.fileno(),1);os.dup2(stream.fileno(),2);sys.stdout=stream;sys.stderr=stream
    k=ctypes.WinDLL('kernel32',use_last_error=True);inside=ctypes.c_int()
    k.GetCurrentProcess.restype=ctypes.c_void_p
    ok=k.IsProcessInJob(ctypes.c_void_p(k.GetCurrentProcess()),None,ctypes.byref(inside))
    record=dict(pid=os.getpid(),argv=[sys.executable,'-u','-m',a.module,*a.args],log=log.relative_to(ROOT).as_posix(),
                started=datetime.now().isoformat(),outside_windows_job=bool(ok) and not bool(inside.value),launcher='hidden Win32_Process.Create; no system settings changed')
    write(logs/f'{a.name}-process.json',record)
    if not record['outside_windows_job']:raise RuntimeError('Worker unexpectedly inherited a Windows Job')
    os.environ['PYTHONUTF8']='1';os.environ['PYTHONDONTWRITEBYTECODE']='1';sys.dont_write_bytecode=True
    sys.argv=[a.module,*a.args]
    try:runpy.run_module(a.module,run_name='__main__')
    except Exception:traceback.print_exc();raise
    finally:stream.flush()


if __name__=='__main__':main()
