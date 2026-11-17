"""Final read-only protections and sanitized verification metadata."""
import subprocess
from urllib.request import urlopen
import re
from scripts.round08_common import *
from scripts.round08_protect import check

def main():
    protection=check()
    if (ROOT/'docs/ai/results/ROUND-08-freeze.json').exists():
        frozen=read(ROOT/'docs/ai/results/ROUND-08-freeze.json')
        for name,sha in frozen['files'].items():assert digest(ROOT/name)==sha,name
        protection['frozen_code_commit']=frozen['code_commit']
    if DONE.exists():
        from scripts.round08_confirmation import verify_prep
        protection['prep_manifest_files_unchanged']=len(verify_prep()['checked'])
    changed=subprocess.check_output(['git','diff','--name-only','aacc036','--'],text=True,encoding='utf-8').splitlines()
    forbidden=[p for p in changed if p.startswith('var/') or Path(p).suffix.lower() in ('.pdf','.png','.jpg','.wav','.mp4','.mp3','.m4a','.mid','.midi','.pt','.pth','.ckpt','.safetensors','.onnx')]
    assert not forbidden,forbidden
    for path in ['docs/ai/instructions/ROUND-08.md','docs/ai/instructions/ROUND-08-PREP.md','docs/ai/reviews/ROUND-07-claude-review.md']:
        original=subprocess.check_output(['git','show','47cfaee:'+path])
        current=subprocess.check_output(['git','show','HEAD:'+path]);assert original==current,path
    protection.update(first_three_documents_unchanged=True,no_user_derivatives_or_models_committed=True)
    modified_tests=subprocess.check_output(['git','diff','--name-only','--diff-filter=M','aacc036','--','tests'],text=True).strip()
    assert not modified_tests,modified_tests
    protection['existing_tests_unchanged']=True
    weights=[]
    for item in read(ROOT/'docs/model-lock.json')['files']:
        path=runtime.VAR/'models/adt-str'/item['file']
        assert digest(path)==item['sha256'],item['file']
        weights.append(dict(file=item['file'],matches_lock=True))
    protection['original_model_files']=weights
    korean={}
    for path in ['docs/ai/progress/ROUND-08.md','docs/ai/results/ROUND-08.md']:
        value=(ROOT/path).read_bytes().decode('utf-8',errors='strict')
        assert '\ufffd' not in value and not re.search(r'\?{2,}',value),path
        count=sum('가'<=c<='힣' for c in value);assert count>100
        korean[path]=dict(utf8=True,hangul=count,sha256=digest(ROOT/path))
    assert (ROOT/'docs/ai/progress/ROUND-08.md').read_text(encoding='utf-8').count('| 시각(KST) |')==1
    protection['korean']=korean
    with urlopen('http://127.0.0.1:8000/health',timeout=10) as response:protection['user_health']=dict(status=response.status,body=json.load(response))
    pid=json.loads(subprocess.check_output(['powershell','-NoProfile','-Command','(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess | ConvertTo-Json -Compress'],text=True))
    assert pid==63008,pid
    protection['user_server_pid_unchanged']=pid
    protection['no_merges']=not subprocess.check_output(['git','rev-list','--merges','aacc036..HEAD'],text=True).strip()
    assert protection['no_merges']
    protection['confirmation']=optional_ledger=read(OUT/'confirmation.json') if (OUT/'confirmation.json').exists() else dict(status='unused')
    protection['confirmation']={k:v for k,v in optional_ledger.items() if k in ('status','started','finished','completed','code_commit','label','hama_independent')}
    write(ROOT/'docs/verification/round-08-protections.json',protection)
    print(dict(protected=True,user_server_pid=pid,confirmation_status=optional_ledger['status'],utf8=True),flush=True)

if __name__=='__main__':main()
