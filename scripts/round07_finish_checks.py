"""Read-only final protection audit, plus UTF-8 round-trip verification."""
import json,subprocess,sys
from pathlib import Path
from urllib.request import urlopen
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_protect import inspect
from scripts.round07_pdf_eval import digest,write
from scripts.round07_final import barrier


def main():
    freeze=barrier();baseline=json.loads((runtime.VAR/'qa/round07/protection-baseline.json').read_text(encoding='utf-8'))
    assert inspect()==baseline
    protected=['docs/ai/instructions/ROUND-01.md','docs/ai/instructions/ROUND-02.md','docs/ai/instructions/ROUND-06.md',
               'backend/app/notation','backend/app/practice','frontend/style.css','frontend/app.js','docs/runtime-config.json',
               'evaluation/real.py','evaluation/metrics','evaluation/datasets','evaluation/PROTOCOL.md',
               'training/manifest.json','training/selection.json','training/round05-selection.json']
    unchanged={path:not subprocess.check_output(['git','diff','--name-only','ffd5030','--',path],text=True).strip() for path in protected}
    assert all(unchanged.values()),unchanged
    existing_tests=subprocess.check_output(['git','diff','--name-only','--diff-filter=M','ffd5030','--','tests'],text=True).strip()
    assert not existing_tests,existing_tests
    added=subprocess.check_output(['git','diff','--name-only','--diff-filter=A','ffd5030','--'],text=True).splitlines()
    forbidden=[p for p in added if Path(p).suffix.lower() in ('.pdf','.png','.jpg','.wav','.mp3','.m4a','.mp4','.mid','.midi','.pt','.pth','.ckpt','.safetensors','.onnx') or p.startswith('var/')]
    assert not forbidden,forbidden
    first=subprocess.check_output(['git','show','3c66781:docs/ai/instructions/ROUND-07.md'])
    current=subprocess.check_output(['git','show','HEAD:docs/ai/instructions/ROUND-07.md'])
    assert first==current
    korean={}
    for relative in ('docs/ai/progress/ROUND-07.md','docs/ai/results/ROUND-07.md'):
        path=runtime.ROOT/relative;text=path.read_bytes().decode('utf-8',errors='strict')
        assert '\ufffd' not in text and sum('가'<=c<='힣' for c in text)>100
        korean[relative]=dict(utf8=True,replacement_chars=0,hangul=sum('가'<=c<='힣' for c in text),sha256=digest(path))
    weight_rows=[]
    for item in json.loads((runtime.ROOT/'docs/model-lock.json').read_text(encoding='utf-8'))['files']:
        path=runtime.VAR/'models/adt-str'/item['file']
        match=digest(path)==item['sha256'];assert match
        weight_rows.append(dict(file=item['file'],matches_lock=True))
    main_branch=subprocess.check_output(['git','--no-optional-locks','-C','C:/Project/drumscribe','branch','--show-current'],text=True).strip()
    main_head=subprocess.check_output(['git','--no-optional-locks','-C','C:/Project/drumscribe','rev-parse','HEAD'],text=True).strip()
    assert main_branch=='main'
    with urlopen('http://127.0.0.1:8000/health',timeout=10) as response:health=dict(status=response.status,body=json.load(response))
    pid=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command',"(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess | ConvertTo-Json -Compress"],text=True))
    report=dict(unchanged=unchanged,existing_test_expectations_unchanged=True,instructions_first_commit_unchanged=True,
        references=baseline['references'],freeze_checks=baseline['freeze'],weights=weight_rows,
        no_user_media_derivatives_or_weights_added=not forbidden,added_files=added,korean=korean,
        main=dict(branch=main_branch,head=main_head,expected_initial_head='ffd5030af3aca5e66dbaa89d5f2f7c4220f9d188'),
        user_server=dict(pid=pid,initial_observed_pid=63008,same_pid=pid==63008,health=health),
        current_branch=subprocess.check_output(['git','branch','--show-current'],text=True).strip(),
        no_merges=not subprocess.check_output(['git','rev-list','--merges','ffd5030..HEAD'],text=True).strip(),
        frozen_code_commit=freeze['code_commit'],scope='Only ROUND-07 worktree writes, except approved drumscribe conda installs; model junctions read only; GPU inference serialized; no system settings/desktop automation/PR/merge')
    assert health['status']==200 and report['user_server']['same_pid']
    write(runtime.ROOT/'docs/verification/round-07-protections.json',report)
    print(json.dumps(dict(references=len(baseline['references']),all_checks=True,user_pid=pid,utf8=korean),ensure_ascii=False))


if __name__=='__main__':main()
