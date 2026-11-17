"""ROUND-09 local paths, progress and holdout boundary."""
from datetime import datetime, timedelta
from pathlib import Path
import hashlib
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'var/qa/round09'
SOURCE = Path('C:/Project/drumscribe/var/real')
TUNING = [(s,n) for s,levels in [('shutdown',(1,2)),('cheongrok',(1,2)),('gaehwa',(1,2,3)),('pichailban',(1,2,3)),('hama',(1,2,3)),('oort',(1,2,3))] for n in levels]
SEEDS_C = (9091,9092,9093)
SEEDS_D = (909101,909102,909103)

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def write(path, value):
    path = Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def digest(path):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def progress(stage, detail, immediate=''):
    now=datetime.now();path=ROOT/'docs/ai/progress/ROUND-09.md'
    content=path.read_text(encoding='utf-8') if path.exists() else '| 시각(KST) | 단계·작업명 | 모델 | 상태·완료 근거 / 남은 작업·재개 방법 | 다음 보고 |\n|---|---|---|---|---|\n'
    if immediate:content='즉시 보고: '+immediate+'\n\n'+content[content.index('| 시각'):]
    ledger=OUT/'confirmation.json';used=read(ledger)['status'] if ledger.exists() else '미사용'
    content+=f'| {now:%Y-%m-%d %H:%M} | {stage} | Codex | {detail.replace(chr(124),"/")} 확인용: {used}. | {(now+timedelta(minutes=30)):%H:%M} |\n'
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(content,encoding='utf-8')
    assert '\ufffd' not in content

def protection():
    paths=list((ROOT/'docs/ai/instructions').glob('*.md'))
    paths += [p for s,n in TUNING for p in (SOURCE/s).glob(f'lv{n}.reference*.json')]
    current={str(p):digest(p) for p in paths}
    baseline=OUT/'protection.json'
    if not baseline.exists():write(baseline,current)
    assert read(baseline)==current
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip()=='feat/round-09-timing'
    return dict(unchanged=len(paths))

if __name__=='__main__':
    import sys
    progress(*sys.argv[1:])
