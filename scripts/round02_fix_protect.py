"""Read-only protection snapshot; copyrighted source paths never leave var/real."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    destination=runtime.VAR/'real/fix-protection.json'
    sources=json.loads((runtime.VAR/'real/shutdown/sources.json').read_text(encoding='utf-8'))
    base=Path('C:/Users/ho270/OneDrive/바탕 화면')
    originals=[]
    for item in sources:
        folder=base/'드럼 악보/악보_열드럼' if item['kind']=='pdf' else base/'드럼 영상/합주용 영상'
        assert sha(folder/item['name'])==item['sha256']
        originals.append({'kind':item['kind'],'level':item['level'],'sha256':item['sha256']})
    files=[*runtime.ROOT.glob('docs/ai/instructions/*.md'),
           *runtime.ROOT.glob('evaluation/datasets/**/*.json'),
           runtime.ROOT/'evaluation/metrics/onsets.py',runtime.ROOT/'evaluation/PROTOCOL.md',
           runtime.ROOT/'docs/ai/ROADMAP.md',
           *runtime.VAR.glob('real/shutdown/lv*.reference.json')]
    if destination.exists():
        # G8 explicitly permits appended reference-only data. The baseline
        # snapshot still verifies every pre-existing protected file verbatim.
        frozen=json.loads(destination.read_text(encoding='utf-8'))
        files=[runtime.ROOT/p for p in frozen['files']]
    snapshot={'files':{p.relative_to(runtime.ROOT).as_posix():sha(p) for p in files},
              'originals':originals,
              'main':subprocess.check_output(['git','rev-parse','main'],text=True).strip(),
              'port8000':subprocess.check_output(['powershell','-NoProfile','-Command','Get-NetTCPConnection -State Listen -LocalPort 8000 | Select-Object -ExpandProperty OwningProcess -Unique'],text=True).strip()}
    if destination.exists():
        assert snapshot==json.loads(destination.read_text(encoding='utf-8')),'Protection snapshot changed'
        print('All protected hashes, five originals, main and port8000 PID unchanged')
    else:
        destination.write_text(json.dumps(snapshot,indent=2)+'\n',encoding='utf-8')
        print('Protection snapshot frozen; port8000 PID',snapshot['port8000'])
if __name__=='__main__': main()
