"""ROUND-12 state belongs exclusively to this worktree."""
from datetime import datetime, timedelta
import subprocess
from scripts.round09_common import ROOT, SOURCE, TUNING, SEEDS_C, SEEDS_D, read, write, digest

OUT = ROOT/'var/qa/round12'
MEDIA = ROOT/'var/real/round12'
SEEDS_E = (101001, 101002, 101003)
SEEDS_F = (121001, 121002, 121003)
SEEDS_AB = (8081,8082,8083,808101,808102,808103)
TUNING_SEEDS = SEEDS_AB + SEEDS_C + SEEDS_D + SEEDS_E

def protection():
    assert ROOT.resolve().as_posix().lower() == 'c:/project/drumscribe-round07'
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip() == 'feat/round-12-timing'
    paths = list((ROOT/'docs/ai/instructions').glob('*.md'))
    paths += [p for s,n in TUNING for p in (SOURCE/s).glob(f'lv{n}.reference*.json')]
    current = {str(p):digest(p) for p in paths}
    baseline = OUT/'protection.json'
    if not baseline.exists(): write(baseline,current)
    assert read(baseline) == current

def progress(stage, detail, immediate=''):
    now = datetime.now(); path = ROOT/'docs/ai/progress/ROUND-12.md'
    content = path.read_text(encoding='utf-8') if path.exists() else '| 시각(KST) | 단계·작업명 | 모델 | 상태·완료 근거 / 남은 작업·재개 방법 | 다음 보고 |\n|---|---|---|---|---|\n'
    if immediate: content = '즉시 보고: '+immediate+'\n\n'+content[content.index('| 시각'):]
    used = read(OUT/'confirmation.json')['status'] if (OUT/'confirmation.json').exists() else '미사용'
    content += f'| {now:%Y-%m-%d %H:%M} | {stage} | Codex | {detail.replace(chr(124),"/")} 확인용 E·아니 근데 진짜: {used}. | {(now+timedelta(minutes=30)):%H:%M} |\n'
    path.parent.mkdir(parents=True,exist_ok=True); path.write_text(content,encoding='utf-8')
    assert '\ufffd' not in content

if __name__ == '__main__':
    import sys
    protection(); progress(*sys.argv[1:])
