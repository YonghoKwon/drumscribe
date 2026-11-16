"""FIX-C progress in the requested single-table format."""
from datetime import datetime, timedelta
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
STAGES = ['지시서 선커밋', 'peak 정규화·캐시·회귀', '디자인 merge·동작 검증', '게이트 순차 재측정', '결과·보호 검사·push']


def update(stage, note, immediate='', percent=0):
    now = datetime.now().astimezone()
    lines = [f'즉시 보고: {immediate}', ''] if immediate else []
    next_report = '없음(완료)' if stage >= len(STAGES) else f'{now+timedelta(hours=1):%H:%M} KST 또는 단계 전환'
    lines += [f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-01-FIX-C | 모델: gpt-6.1-sol high | 다음 보고 시각: {next_report}', '',
              '| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |', '|---|---|---:|---|---|']
    for i, name in enumerate(STAGES):
        state = '완료' if i < stage else '진행' if i == stage else '대기'
        lines.append(f'| {name} | {state} | {100 if i < stage else percent if i == stage else 0}% | {"완료" if i < stage else "검증 진행에 따름"} | {note if i == stage else "상세 증거는 결과 파일 참조"} |')
    lines.append('| 사용자 수용 | 확정 | 해당 없음 | 2026-11-16 | G3·G4·G7 미달을 초안으로 수용. 약한 타격 포함, 정확도 개선은 후속 필수. |')
    lines.append(f'| 전체 | {"완료" if stage >= len(STAGES) else "진행"} | {min(100, round(100*(stage+percent/100)/len(STAGES)))}% | {now:%H:%M} 기준 | {note} |')
    (ROOT/'docs/ai/progress/ROUND-01.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')


if __name__ == '__main__':
    update(int(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv)>3 else '')
