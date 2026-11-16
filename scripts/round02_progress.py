"""Write ROUND-02's single progress table, without touching instructions."""
import argparse
from datetime import datetime, timedelta
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('step', choices=['A', 'B', 'C', 'D', 'done', 'blocked'])
p.add_argument('note')
p.add_argument('--immediate', default='')
a = p.parse_args()
now = datetime.now()
path = Path('docs/ai/progress/ROUND-02.md')
previous = path.read_text(encoding='utf-8') if path.exists() else ''
immediate = a.immediate or (previous.splitlines()[0][7:] if previous.startswith('즉시 보고: ') else '')
due='없음(완료)' if a.step=='done' else f'{now + timedelta(hours=1):%H:%M} KST'
lines = [f'즉시 보고: {immediate}', '',
         f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-02 | 모델: gpt-6.1-sol high | 다음 보고 시각: {due}', '',
         '| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |',
         '|---|---|---:|---|---|']
steps = ['A', 'B', 'C', 'D']
names = ['모델 독립 정답 작성', 'main 기준 측정·즉시 보고', '모드·박자·기보·채보 개선', '고정 세트·실제 곡 검증']
idx = steps.index(a.step) if a.step in steps else (4 if a.step == 'done' else 0)
for i, (step, name) in enumerate(zip(steps, names)):
    state = '완료' if i < idx else ('진행' if i == idx else '대기')
    if a.step == 'blocked' and i == idx:
        state = '차단'
    lines.append(f'| {step} {name} | {state} | {100 if i < idx else 0}% | {"완료" if i < idx else "미정"} | {a.note if i == idx else "순서 A→B→C→D 준수"} |')
eta=f'{now:%H:%M} KST' if a.step=='done' else '미정'
lines += [f'| 차단/결정 필요 | 보고 | 해당 없음 | 해당 없음 | {immediate or "없음"} |',
          f'| 전체 | {"완료" if a.step == "done" else "진행"} | {idx*25}% | {eta} | {a.note.rstrip(".")}; PR·merge 없음 |']
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
