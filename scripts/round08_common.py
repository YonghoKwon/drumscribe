"""ROUND-08 paths, UTF-8 progress, and the protected confirmation boundary."""
from datetime import datetime, timedelta
from pathlib import Path
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime

OUT = runtime.VAR / 'qa/round08'
SOURCE = Path('C:/Project/drumscribe/var/real')
DONE = SOURCE / 'round08-prep-done.json'
TUNING = [('shutdown',1),('shutdown',2),('cheongrok',1),('cheongrok',2),
          ('gaehwa',1),('gaehwa',2),('gaehwa',3),('pichailban',1),('pichailban',2),('pichailban',3)]
CONFIRMATION = [(s,n) for s in ('hama','oort') for n in (1,2,3)]

def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def confirmation_guard(song=None, seed=None):
    if song not in ('hama','oort') and seed not in (808101,808102,808103):return
    ledger=OUT/'confirmation.json'
    if not DONE.is_file() or not ledger.exists() or read(ledger).get('status')!='running':
        raise RuntimeError('Held-out inputs require the frozen one-shot confirmation runner and PREP completion')

def progress(stage, detail, immediate=''):
    now = datetime.now()
    path = ROOT/'docs/ai/progress/ROUND-08.md'
    if not path.exists():
        path.write_text('| 시각(KST) | 단계·작업명 | 모델 | 상태·완료 근거 / 남은 작업·재개 방법 | 다음 보고 |\n|---|---|---|---|---|\n',encoding='utf-8')
    content = path.read_text(encoding='utf-8')
    if immediate:
        content = content[content.index('| 시각'):]
        content = f'즉시 보고: {immediate}\n\n'+content
    ledger = OUT/'confirmation.json'
    used = read(ledger).get('status','미사용') if ledger.exists() else '미사용'
    row=f'| {now:%Y-%m-%d %H:%M} | {stage} | Codex | {detail.replace(chr(124),"/")} 확인용: {used}. | {(now+timedelta(minutes=30)):%H:%M} |\n'
    if immediate:path.write_text(content+row,encoding='utf-8')
    else:
        with path.open('a',encoding='utf-8') as f:f.write(row)
    assert '\ufffd' not in path.read_text(encoding='utf-8')

if __name__ == '__main__':
    progress(*sys.argv[1:])
