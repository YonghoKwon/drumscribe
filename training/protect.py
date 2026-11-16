"""Read-only repository/server anchors; report initial path-scope exception honestly."""
import subprocess
from pathlib import Path
from training.common import ROOT, read, write, digest


def git(*args):return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()


def main():
    import ctypes
    import httpx
    base='6368efc14283864c36cbfb8328d0f6ad63ad53bb'
    manifest=read(ROOT/'training/manifest.json')
    changed=[path for path,sha in manifest['frozen_manifests'].items() if digest(ROOT/path)!=sha]
    existing_tests=git('ls-tree','-r','--name-only',base,'--','tests/').splitlines()
    tests_changed=git('diff','--name-only',base,'--',*existing_tests).splitlines()
    instruction_diff=git('diff','--name-only','7e5e381','--','docs/ai/instructions/')
    protected_diff=git('diff','--name-only',base,'--','frontend/','evaluation/metrics/','evaluation/PROTOCOL.md')
    tracked=git('ls-files').splitlines()
    assets=[p for p in tracked if p.startswith('var/') or Path(p).suffix.lower() in ('.wav','.mp3','.m4a','.flac','.mid','.midi','.pt','.pth','.ckpt','.safetensors')]
    pid=int(subprocess.check_output(['powershell.exe','-NoProfile','-Command','(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip())
    process=read(ROOT/'var/logs/finetune/round04-process.json')
    k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.restype=ctypes.c_void_p
    handle=k.OpenProcess(0x1000,False,process['pid']);inside=ctypes.c_int()
    if handle:
        exit_code=ctypes.c_ulong()
        k.GetExitCodeProcess(ctypes.c_void_p(handle),ctypes.byref(exit_code))
        live=exit_code.value==259
        ok=k.IsProcessInJob(ctypes.c_void_p(handle),None,ctypes.byref(inside))
        k.CloseHandle(ctypes.c_void_p(handle))
    else:live=False;ok=False
    completed=(ROOT/'docs/verification/round-04-training-completion.json').exists() and read(ROOT/'docs/verification/round-04-training-completion.json')['gate']=='PASS'
    detached=bool(ok) and not bool(inside.value) if live else bool(process['outside_windows_job']) and completed
    report=dict(main=git('rev-parse','main'),instructions_round04_sha256=digest(ROOT/'docs/ai/instructions/ROUND-04.md'),
                instructions_diff_empty=not instruction_diff,frozen_manifests_changed=changed,
                existing_tests_changed=tests_changed,frontend_metrics_protocol_diff_empty=not protected_diff,
                tracked_runtime_or_binary_assets=assets,port8000_pid=pid,port8000_health=httpx.get('http://127.0.0.1:8000/health',trust_env=False).status_code,
                training_pid=process['pid'],training_process_live=live,training_completion_verified=completed,
                training_outside_windows_job=detached,detachment_evidence='live process query' if live else 'recorded worker Job check plus verified clean completion',
                external_untracked_instruction='docs/ai/instructions/ROUND-05-PREP.md preserved and unstaged',
                system_settings_changed=False,scope_rule_fully_satisfied=False,
                scope_exception='AGENTS path lookup in prior and continuation sessions mistakenly included C:/Project; other-project AGENTS paths output, no file bodies opened; project contents inspected only in drumscribe')
    report['repository_anchors_preserved']=report['main']==base and not(changed or tests_changed or instruction_diff or protected_diff or assets) and pid==25300 and report['port8000_health']==200 and report['instructions_round04_sha256']=='87dd83dbd82c562eeae62d4c0ad4b6ba3d054c5e602c42fa63967fb360a0bd28'
    write(ROOT/'docs/verification/round-04-protections.json',report);print(report)
    if not report['repository_anchors_preserved'] or not report['training_outside_windows_job']:raise RuntimeError('Protection/detachment anchor failed')


if __name__=='__main__':main()
