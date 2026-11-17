"""One UTF-8 progress table, including the confirmation-use ledger."""
from datetime import datetime, timedelta
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def update(stage, note, immediate='', confirmation='미사용'):
    now = datetime.now()
    finished=stage=='done'
    text = f'즉시 보고: {immediate}\n\n' if immediate else ''
    text += '| 시각(KST) | 단계·작업명 | 모델 | 상태 | 완료·근거 / 남은 작업·재개 방법 | 다음 보고 |\n|---|---|---|---|---|---|\n'
    names = {'A': 'PDF 서버', 'B': '대조·수정 화면', 'C': '실시간 엔진', 'D': '실시간 화면', 'E': '측정·최종 보고'}
    for code, name in names.items():
        detail = note if code == stage or finished and code=='E' else '해당 단계 커밋·검증 기록 참조' if finished or code < stage else 'A→B→C→D→E 순서 유지'
        next_report='종료' if finished else (now+timedelta(minutes=30)).strftime('%H:%M')
        text += f'| {now:%Y-%m-%d %H:%M} | {code} {name} | Codex | {"완료" if finished or code < stage else "진행" if code == stage else "대기"} | {detail.replace(chr(124), "/")} | {next_report} |\n'
    text += f'| 보호·인계 | 공통 | Codex | 확인 | 피차일반 확인용: {confirmation}. 가져오기·엔진 freeze commit 전 사용 금지. 정답 SHA256 대조, 원본 읽기 전용, 새 출력 var/, 8000 보존, GPU 직렬. 미완료 시 현재 단계부터 계속. | — |\n'
    path = ROOT/'docs/ai/progress/ROUND-07.md'
    path.write_text(text, encoding='utf-8')
    assert path.read_text(encoding='utf-8') == text and '\ufffd' not in text


if __name__ == '__main__':
    update(*sys.argv[1:])
