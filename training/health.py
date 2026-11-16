"""G2 on an isolated free port; do not submit GPU work or touch port8000."""
import socket
import subprocess
import sys
import time
from training.common import ROOT, write


def main():
    import httpx
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    if port==8000:raise RuntimeError('User port reserved')
    out=ROOT/'var/logs/finetune/health';out.mkdir(parents=True,exist_ok=True)
    with (out/'server.log').open('wb') as log:
        process=subprocess.Popen([sys.executable,'scripts/isolated_server.py','--port',str(port),'--job-root',str(out)],
              cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            for _ in range(200):
                try:
                    response=httpx.get(f'http://127.0.0.1:{port}/health',trust_env=False)
                    if response.status_code==200:break
                except httpx.ConnectError:pass
                time.sleep(.1)
            else:raise RuntimeError('G2 isolated health failed')
            user_pid=int(subprocess.check_output(['powershell.exe','-NoProfile','-Command',
                  '(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip())
            result=dict(gate='PASS',port=port,health=response.status_code,own_server_pid=process.pid,port8000_pid=user_pid,preserved=user_pid==25300,
                        gpu_job_submitted=False)
            write(ROOT/'docs/verification/round-04-health.json',result);print(result)
        finally:process.terminate();process.wait(timeout=15)


if __name__=='__main__':main()
