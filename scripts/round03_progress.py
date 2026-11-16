"""Keep ROUND-03's single progress table current at step transitions."""
import argparse
from datetime import datetime, timedelta
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('step', type=int, choices=range(5))
p.add_argument('note')
p.add_argument('--immediate', default='')
a = p.parse_args()
now = datetime.now()
names = ['A 정답 고정', 'B 처음 보는 곡 기준선', 'C 선택용 개선', 'D 검증·자체 리뷰']
lines = ([f'즉시 보고: {a.immediate}', ''] if a.immediate else []) + [
    f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-03 | 모델: GPT-6 Codex | 다음 보고 시각: ' +
    ('없음(완료)' if a.step == 4 else (now + timedelta(hours=1)).strftime('%H:%M KST')), '',
    '| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |', '|---|---|---:|---|---|']
for i, name in enumerate(names):
    lines.append(f'| {name} | {"완료" if i < a.step else "진행" if i == a.step else "대기"} | '
                 f'{100 if i < a.step else 0}% | {"완료" if i < a.step else "미정"} | '
                 f'{a.note if i == min(a.step, 3) else "A→B→C→D 순서"} |')
lines.append(f'| 전체 | {"완료" if a.step == 4 else "진행"} | {a.step * 25}% | 미정 | 사용자 8000 보존, GPU 순차, PR·merge 없음 |')
Path('docs/ai/progress/ROUND-03.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
