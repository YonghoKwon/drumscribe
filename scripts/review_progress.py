"""REVIEW-B single-table progress, repository-local writes only."""
from datetime import datetime, timedelta
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def update(stage, note, immediate='', percent=0):
    now = datetime.now().astimezone()
    names = ['지시서 선커밋', 'A 리뷰·수정', 'A 재검증', 'B 통합 경로·라이드', 'B 모델·설정·결합 측정', '결과·보호 검사·push']
    lines = ([f'즉시 보고: {immediate}', ''] if immediate else [])
    next_report = '없음(완료)' if stage >= len(names) else f'{now+timedelta(hours=1):%H:%M} KST'
    lines += [f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-01-REVIEW-B | 모델: gpt-6.1-sol high | 다음 보고 시각: {next_report}', '',
              '| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |', '|---|---|---:|---|---|']
    for i, name in enumerate(names):
        state = '완료' if i < stage else '진행' if i == stage else '대기'
        lines.append(f'| {name} | {state} | {100 if i < stage else percent if i == stage else 0}% | {"완료" if i < stage else "측정 진행에 따름"} | {note if i == stage else "상세 증거는 결과 파일 참조"} |')
    lines.append('| 사용자 결정 | 보고 | 해당 없음 | 사용자 일정 | 정확도 수용·향후 구성, iOS 실기기·방화벽·인증서 확인. PR/병합 없음. |')
    overall = min(100, round(100*(stage+percent/100)/len(names)))
    lines.append(f'| 전체 | {"완료" if stage >= len(names) else "진행"} | {overall}% | {now:%H:%M} 기준 | {note} |')
    (ROOT/'docs/ai/progress/ROUND-01.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')


if __name__ == '__main__':
    update(int(sys.argv[1]), sys.argv[2], sys.argv[3] if len(sys.argv)>3 else '')
