"""ROUND-06 single-table UTF-8 progress; no prior-round ledger mutations."""
from datetime import datetime, timedelta
from training.common import ROOT
from scripts.round05_progress import verified_text


def update(stage, note, immediate='', complete=False):
    now = datetime.now()
    text = (f'즉시 보고: {immediate}\n\n' if immediate else '')
    text += '| 시각(KST) | 단계·작업명 | 모델 | 상태 | 완료·근거 / 남은 작업·재개 방법 | 다음 보고 |\n|---|---|---|---|---|---|\n'
    names = {'A':'통합·검증·독립 리뷰', 'B':'전체 악보·시작 위치', 'C':'음향 기준 시계 보정', 'D':'고정 3구성·처리시간', 'E':'최종 보고·보호 확인'}
    for code, name in names.items():
        done = complete or code < stage
        detail = note if code == stage else '산출물: docs/verification/round-06-*.json, 로컬 파생물 var/real 및 var/qa/round06' if done else 'A→B→C→D→E 순서 유지'
        text += f'| {now:%Y-%m-%d %H:%M} | {code} {name} | Codex | {"완료" if done else "진행" if code == stage else "대기"} | {detail.replace(chr(124), chr(92)+chr(124))} | {"종료" if complete else (now+timedelta(minutes=30)).strftime("%H:%M")} |\n'
    text += '| 보호·인계 | 공통 | Codex | 확인 | 기본 original. 피차일반 ROUND-05 평가 완료; C 사전 방법 커밋 뒤 시계 보정 후 재측정만 허용, 재선택 없음. 정답 음표 불변, 사용자자료·데이터·가중치 미커밋, GPU 직렬, 8000·다른 작업트리 보존. | — |\n'
    verified_text(ROOT/'docs/ai/progress/ROUND-06.md', text)


if __name__ == '__main__':
    import sys
    update(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv)>3 else '')
