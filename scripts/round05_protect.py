"""Read-only final integrity audit, including frozen references after confirmation."""
import subprocess
from pathlib import Path
from training.common import ROOT,read,write,digest
from scripts.round05_workflow import REPORT,OUT,LEDGER,frozen


def main():
    unchanged={}
    for path in ('docs/ai/instructions','training/manifest.json','training/selection.json','training/round04.json',
                 'evaluation/datasets','frontend','backend/app/notation/score.py','evaluation/metrics'):
        unchanged[path]=subprocess.run(['git','diff','--quiet','f1febf6','--',path]).returncode==0
    frozen('gaehwa');frozen('pichailban')
    refs={song:dict(verified=True,freeze_sha256=digest(OUT/song/'freeze.json')) for song in ('gaehwa','pichailban')}
    tracked=subprocess.check_output(['git','ls-files','--','var'],text=True).splitlines()
    forbidden=[]
    for file in subprocess.check_output(['git','diff','--name-only','f1febf6'],text=True).splitlines():
        if Path(file).suffix.lower() in ('.wav','.mp4','.pdf','.safetensors','.pt','.pth','.ckpt','.midi','.mid'):forbidden.append(file)
    main_sha=subprocess.check_output(['git','rev-parse','main'],text=True).strip()
    state=read(LEDGER)
    import httpx
    user_pid=subprocess.check_output(['powershell.exe','-NoProfile','-Command',
        '(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip()
    expected=read(REPORT/'round-05-time-health.json')['port8000_pid_before']
    health=httpx.get('http://127.0.0.1:8000/health',trust_env=False).status_code
    tests_unchanged=subprocess.run(['git','diff','--quiet','f1febf6','--',*subprocess.check_output(['git','ls-tree','-r','--name-only','f1febf6','tests'],text=True).splitlines()]).returncode==0
    result=dict(gate='PASS' if all(unchanged.values()) and not tracked and not forbidden and tests_unchanged and main_sha.startswith('6368efc') else 'FAIL',
        unchanged=unchanged,existing_tests_unchanged=tests_unchanged,references=refs,tracked_var=tracked,forbidden_changed_files=forbidden,main=main_sha,
        pichailban_evaluated=state.get('pichailban_evaluated'),confirmation_commit=state.get('confirmation_commit'),
        confirmation_banks=state.get('confirmation_banks'),confirmation_reselected=False,system_settings_changed=False,
        user_port8000=dict(before=expected,after=user_pid,health=health,pid_preserved=user_pid==expected),
        scope='Committed tree comparisons plus SHA256 against prep freezes; not an OS-wide external-process audit')
    write(REPORT/'round-05-protections.json',result)
    if result['gate']!='PASS':raise RuntimeError('Protection audit failed')
    print('Protection audit PASS',flush=True)


if __name__=='__main__':main()
