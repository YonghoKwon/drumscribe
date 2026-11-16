"""Read-only reference hashes and user-server identity; writes this worktree only."""
from pathlib import Path
import hashlib,json,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_pdf_eval import SOURCE,write,digest


def inspect():
    rows=[]
    for path in sorted(SOURCE.glob('*/lv*.reference.json')):
        rows.append(dict(path=str(path.relative_to(SOURCE)),sha256=digest(path)))
    frozen=[]
    for path in SOURCE.glob('*/freeze.json'):
        data=json.loads(path.read_text(encoding='utf-8'))
        for entry in data['files']:
            target=path.parent/entry['file']
            if not target.name.endswith('.reference.json'):continue
            match=digest(target)==entry['sha256'];assert match, str(target)
            frozen.append(dict(song=path.parent.name,file=entry['file'],sha256=entry['sha256'],match=match))
    return dict(references=rows,freeze=frozen,instructions_sha256=digest(runtime.ROOT/'docs/ai/instructions/ROUND-07.md'))


if __name__=='__main__':
    current=inspect();path=runtime.VAR/'qa/round07/protection-baseline.json'
    if path.exists():assert current==json.loads(path.read_text(encoding='utf-8')),'Protected inputs changed'
    else:write(path,current)
    print(json.dumps(dict(reference_files=len(current['references']),freeze_checks=len(current['freeze']),unchanged=True,instructions_sha256=current['instructions_sha256'])))
