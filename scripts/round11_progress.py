"""UTF-8 single-table progress, with explicit resumable stage records."""
from datetime import datetime
from pathlib import Path
import sys

STAGES={
 'fix_text':('C → B 일반 글자 보완','첫 전체 측정에서 다수 음표/리듬은 같지만 H.H Open 같은 일반 글자 누락이 하이햇 개폐를 바꾸는 원인을 확인. 수치 보존.','OFL Tinos 일반 글자 사전 보완 후 같은 18레벨·같은 게이트로 다시 측정. 기대값과 정답은 변경하지 않음.'),
 'A':('준비 → A','지시서 첫 커밋 b2004e9 및 브랜치 푸시; 지정 선행 문서 확인.','CPU·작업트리 전용. 목록 16개와 게이트 18개 차이는 Shut down·청록 Lv3 추가로 18개 측정.'),
 'B':('A → B','18개 원본 가져오기 JSON·해시 및 윤곽선 변환 저장. 곡선 이분·0.0075pt 양자화·evenodd 변형. 실제 두 파일은 문자/글꼴/이미지 0.','OFL Bravura/BravuraText/Edwin 사전으로 인식 연결. GPL 예외 포함 MScore/FreeSerif는 사용 전 보고, 로컬 변환에만 사용하며 재배포하지 않음.'),
 'C':('B → C','윤곽선 전용 모듈과 importer 최소 연결 완료.','18레벨 O1·글자 해시 G1·실제 두 파일 O2·헤드리스 O3 측정. 미달은 FAIL.'),
 'checks':('C 검증','현재 측정과 실패 원인을 var/qa/round11에 보존.','기존 테스트 전체 CPU 실행, 실제 서버 8900~8949 및 393px 확인. 사용자 서버/다른 작업트리는 접근·변경하지 않음.'),
 'done':('결과 정리','수치·게이트·라이선스·잔여 문제는 docs/ai/results/ROUND-11.md 및 var/qa/round11에 기록.','코드·보고서 커밋·푸시. PR/머지 없음. 재현 명령은 결과 문서 참조.'),
}

def progress(stage):
    p=Path('docs/ai/progress/ROUND-11.md')
    old=p.read_text(encoding='utf-8') if p.exists() else ''
    if '??' in old or not old:old='| 시각(KST) | 단계 | 완료·근거 | 다음 작업·남은 문제 |\n|---|---|---|---|\n'
    label,done,next_step=STAGES[stage]
    p.write_text(old+f'| {datetime.now():%Y-%m-%d %H:%M} | {label} | {done} | {next_step} |\n',encoding='utf-8')

if __name__=='__main__':progress(sys.argv[1])
