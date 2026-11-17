"""Copy frozen public test assets into this worktree var; never write upstream."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_pdf_eval import write,digest

UPSTREAM=Path('C:/Project/drumscribe')


def main():
    assets=set()
    for path in (runtime.ROOT/'evaluation/datasets').glob('*.json'):
        data=json.loads(path.read_text(encoding='utf-8'))
        for track in data.get('tracks',[]):
            for field in ('audio','midi'):
                if field in track:assets.add(track[field])
    copied=0;missing=[];directories=set()
    for relative in sorted(assets):
        source=UPSTREAM/relative
        if not source.is_file():missing.append(relative);continue
        parts=Path(relative).parts
        index=next((i for i,x in enumerate(parts) if x in ('audio','midi','stems')),None)
        if index is None:raise RuntimeError('Asset is outside an expected ignored directory: '+relative)
        directory=Path(*parts[:index+1]);directories.add(directory)
        target=runtime.VAR/'readonly-assets'/relative;target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():shutil.copy2(source,target);copied+=1
        assert digest(source)==digest(target)
    for directory in sorted(directories):
        link=runtime.ROOT/directory;target=runtime.VAR/'readonly-assets'/directory
        if not link.exists():
            link.parent.mkdir(parents=True,exist_ok=True)
            subprocess.run(['cmd','/c','mklink','/J',str(link),str(target)],check=True,capture_output=True)
    for name in ('adt-str','finetune'):
        source=UPSTREAM/'var/models'/name;link=runtime.VAR/'models'/name
        if not link.exists():subprocess.run(['cmd','/c','mklink','/J',str(link),str(source)],check=True,capture_output=True)
    source=UPSTREAM/'var/models/adt-str-source';target=runtime.VAR/'models/adt-str-source'
    if not target.exists():shutil.copytree(source,target,ignore=shutil.ignore_patterns('.git','__pycache__','*.pyc'))
    report=dict(public_assets=len(assets),copied=copied,missing=missing,models='read-only junctions: adt-str and finetune; source code copied without .git/cache; writable caches remain this worktree')
    write(runtime.VAR/'qa/round07/assets.json',report);print(json.dumps(report))


if __name__=='__main__':main()
