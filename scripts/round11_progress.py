"""UTF-8 single-table progress, with explicit resumable stage records."""
from datetime import datetime
from pathlib import Path
import sys

STAGES={
 'final_measure':('C 최종 측정','코드 fcad3e0 고정·푸시. PDF 검사 14/14, 전체 135개 중 127 통과·자산 누락 8 실패. 실제 두 파일 O3 393px PASS.','같은 18개 최종 측정 진행: python -m scripts.round11_measure. 완료 후 round11_report 실행, 결과/진행 커밋·푸시. var/qa/round11/freeze.json과 baseline.json 보존. 추가 코드 조정 없음.'),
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
    if stage=='done':
        import json
        base=Path('var/qa/round11')
        rows=json.loads((base/'metrics.json').read_text(encoding='utf-8'))
        real=json.loads((base/'real.json').read_text(encoding='utf-8'))
        done=f'18레벨 측정 완료. 글자 해시/구조 18/18 동일. O1 {sum(r["O1"] for r in rows)} PASS/{sum(bool(r.get("text")) and not r["O1"] for r in rows)} FAIL/{sum(not bool(r.get("text")) for r in rows)} 미검증. G1 FAIL(127/135, 자산 누락8), O2 FAIL, O3 실제 두 파일·393px PASS. 결과/라이선스/그림·재현 명령 기록.'
        next_step='잔여: 개화2·3/피차일반3/오르트2 음표·리듬 차이, 하마37마디 템포, 실제 두 PDF 성부·머리/빔(길이95% 미달), 평가 자산8개 테스트 준비. 재현은 결과 문서의 4개 명령을 같은 작업트리에서 순서대로 실행. main/ROUND-10 병합 없음.'
    p.write_text(old+f'| {datetime.now():%Y-%m-%d %H:%M} | {label} | {done} | {next_step} |\n',encoding='utf-8')

if __name__=='__main__':progress(sys.argv[1])
