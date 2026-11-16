"""Single-table progress for the authorized FIX-B -> FIX-A -> review run."""
import argparse
from datetime import datetime, timedelta
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('step', type=int, choices=range(5))
p.add_argument('note')
p.add_argument('--immediate', default='')
a = p.parse_args()
now = datetime.now()
names = ['FIX-B 1 자동 경로 비교·수정', 'FIX-B 2 킥·햇 및 회귀 분해', 'FIX-A 탐 3종·G8', 'FIX-B 3 전체 diff 1차 리뷰']
lines = [f'즉시 보고: {a.immediate or a.note}', '',
         f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-02-FIX-{"A" if a.step == 2 else "B"} | 모델: GPT-6 Codex | 다음 보고 시각: {"없음(완료)" if a.step == 4 else (now+timedelta(hours=1)).strftime("%H:%M KST")}', '',
         '| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |', '|---|---|---:|---|---|']
for i, name in enumerate(names):
    lines.append(f'| {name} | {"완료" if i < a.step else "진행" if i == a.step else "대기"} | {100 if i < a.step else 0}% | {"완료" if i < a.step else "미정"} | {a.note if i == min(a.step,3) else "지정 순서 준수"} |')
lines.append(f'| 전체 | {"완료" if a.step == 4 else "진행"} | {a.step*25}% | 미정 | 사용자8000 보존, GPU 순차, PR·merge 없음 |')
Path('docs/ai/progress/ROUND-02.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
