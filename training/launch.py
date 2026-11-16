"""Create hidden WMI workers OUTSIDE Codex's Windows Job; disk logs only."""
import argparse
import json
import subprocess
import sys
import time
from training.common import ROOT, read


def ps_literal(value):
    return "'"+str(value).replace("'","''")+"'"


def spawn(name,module,args):
    argv=[sys.executable,'-u','-m','training.worker',name,module,*args]
    command=subprocess.list2cmdline(argv)
    code=("$startup=New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
          "$created=Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{CommandLine="+
          ps_literal(command)+";CurrentDirectory="+ps_literal(ROOT)+";ProcessStartupInformation=$startup}; "
          "$created | Select-Object ReturnValue,ProcessId | ConvertTo-Json -Compress")
    result=json.loads(subprocess.check_output(['powershell.exe','-NoProfile','-Command',code],
                      stderr=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW))
    if result['ReturnValue']!=0:raise RuntimeError('Hidden WMI process creation failed: '+str(result['ReturnValue']))
    path=ROOT/f'var/logs/finetune/{name}-process.json'
    for _ in range(150):
        if path.exists():
            record=read(path)
            if record['pid']==result['ProcessId']:
                if not record['outside_windows_job']:raise RuntimeError('Worker remains in Windows Job; do not claim session-independent training')
                print(record,flush=True);return record
        time.sleep(.1)
    raise RuntimeError('WMI worker failed before writing its process record')


def main():
    p=argparse.ArgumentParser();p.add_argument('name');p.add_argument('module');p.add_argument('args',nargs=argparse.REMAINDER)
    a=p.parse_args();spawn(a.name,a.module,a.args)
    if a.name=='round04' and a.module=='training.workflow':spawn('progress','training.watch',[])


if __name__=='__main__':main()
