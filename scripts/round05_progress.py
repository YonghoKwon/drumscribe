"""UTF-8 source and writes, verified after every progress transition."""
from datetime import datetime, timedelta
from pathlib import Path
from training.common import ROOT


def verified_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')
    restored = path.read_text(encoding='utf-8')
    if restored != text or '\ufffd' in restored or '???' in restored:
        raise RuntimeError('UTF-8 Korean round-trip verification failed: '+str(path))


def update(stage, note, immediate='', evaluated=False, complete=False):
    now=datetime.now()
    note=note.replace('|','\\|').replace('\n',' ')
    text=(f'즉시 보고: {immediate}\n\n' if immediate else '')
    text+=f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-05 | 모델: GPT-6 Codex | 다음 보고: {now+timedelta(minutes=30):%H:%M KST}\n\n'
    text+='| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |\n|---|---|---:|---|---|\n'
    for code,name in [('A','개화 기준선·원인 분석'),('B','조정용 개선·구성 동결'),('C','일회 확인·적용'),('D','표기 차이 조사')]:
        done=complete or code<stage
        status='완료' if done else '진행' if code==stage else '대기'
        detail=note if code==stage else '단계 산출물은 docs/verification/round-05-*.json 및 var/real 아래 보존' if done else 'A→B→C→D 순서 유지'
        text+=f'| {code} {name} | {status} | {100 if done else 0}% | {"완료" if done else "미정"} | {detail} |\n'
    text+=f'| 보호·인계 | 확인 | — | — | 피차일반 평가 {"실행됨: 재평가·재선택 금지, ledger 확인" if evaluated else "미실행: 설정 동결 커밋 전 정답 열람·추론·분리 금지"}. 사용자8000 보존; GPU 순차; 사용자자료 학습·커밋 금지. 재개: `python -m scripts.round05_workflow --help`; 기록 `var/real/round05-ledger.json`. 현재 작업: {note} |\n'
    verified_text(ROOT/'docs/ai/progress/ROUND-05.md',text)


def repair_round04():
    text='''즉시 보고: ROUND-04 A→B→C 완료. 기본 원본 유지(사전 적용규칙 불충족). G3/G8/R3/R6 FAIL; 학습재개 비트일치 7/7 FAIL, maxΔ=0.002026960. F1/F2(고정 체크포인트 평가재현)/F3 PASS.

2026-11-16 | 작업명: ROUND-04 최종 복원 | 모델: GPT-6 Codex | 다음 보고: 종료

| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |
|---|---|---:|---|---|
| A 준비·시험 학습 | 완료 | 100% | 완료 | 공식 train 및 평가31연주 분리, clean-window 규칙 고정; smoke100steps, 0.109479초/step, 전용VRAM 약1.621GB |
| B 본 학습 | 완료 | 100% | 완료 | 계획19883 중14500steps, patience3 조기종료. best step13000, 내부NLL 2.409422→0.754290, 가중치SHA161ac8f3b32d. 추가 학습재개 비트일치 검사7/7 FAIL 유지 |
| C 최종 평가·적용 | 완료 | 100% | 완료 | 내부70입력×2모델×8정책, micro .829732→.973324, w0t1h0. 동결363c057/등록51b7239 후 공개·실제4곡 일회 확인. G3 .838113 FAIL/G4 .814542 PASS/G7 PASS/G8 FAIL/R3 FAIL/R6 FAIL. 실제곡 보호항목 회귀로 기본 원본 유지 |
| 검증·보호 | 완료 | 100% | 완료 | pytest71/71; G2 별도5791 HTTP200; G5 32곡1235마디 오류0; G6 실제API4/4; R1/R2 PASS. F1겹침0, F2공개30+실제4 재현일치, F3원본강제/가중치부재fallback PASS. 사용자8000 PID25300 보존, PR·merge 없음. [결과](../results/ROUND-04.md) |
| 복원 근거·인코딩 | 완료 | 100% | 완료 | ROUND-05에서 결과 파일의 수치로 복원. 기존 파일은 UTF-8 디코딩 실패가 아니라 실제 ASCII 물음표가 저장된 상태여서 인코딩 재지정만으로 복구 불가. 과거 작성 호출의 입력 인코딩 손실로 추정하며 정확한 호출 원인은 미확정. 이후 한국어 리터럴은 UTF-8 소스 파일에 두고 write_text(encoding='utf-8') 후 내용 round-trip 및 물음표·대체문자 검사 |
'''
    verified_text(ROOT/'docs/ai/progress/ROUND-04.md',text)


if __name__=='__main__':
    repair_round04()
    update('A','지시문 원문 커밋 f1febf6 푸시 완료. 평가 제외 마스크 확장·기존 수치 회귀검사 후 개화 원본/미세조정 기준선 실행.')
