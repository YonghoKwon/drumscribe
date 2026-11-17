"""Hash only allowed tuning references and protected worktree files."""
import subprocess
from scripts.round08_common import *

def inspect():
    refs={f'{s}/lv{n}.reference.json':digest(SOURCE/s/f'lv{n}.reference.json') for s,n in TUNING}
    differences={f'{s}/lv{n}':digest(runtime.VAR/'qa/round07/pdf'/s/f'lv{n}/differences.json') for s,n in TUNING}
    instructions={str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'docs/ai/instructions').glob('*.md')}
    return dict(references=refs,round07_differences=differences,instructions=instructions)

def check():
    value=inspect();path=OUT/'protection-baseline.json'
    if not path.exists():write(path,value)
    assert value==read(path),'Protected file hash changed'
    assert subprocess.check_output(['git','branch','--show-current'],text=True).strip()=='feat/round-08-pdf-live'
    assert not subprocess.check_output(['git','diff','aacc036','--','docs/ai/instructions/ROUND-01.md','docs/ai/instructions/ROUND-02.md','docs/ai/instructions/ROUND-07.md','tests/test_live_engine.py','tests/live_engine_test.mjs','tests/test_pdf_scores.py','backend/app/practice','evaluation/real.py','frontend/style.css'],text=True)
    return dict(protected=True,tuning_references=len(value['references']),round07_differences=len(value['round07_differences']))

if __name__=='__main__':print(check())
