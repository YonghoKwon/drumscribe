"""Single-table heartbeat, including enough state to resume without this session."""
from datetime import datetime, timedelta
from training.common import ROOT, write


def update(stage, note, immediate='', step=0, total=0, loss=None, validation=None, eta=None, persist=True):
    now=datetime.now()
    state=dict(time=now.isoformat(),stage=stage,note=note,step=step,total=total,loss=loss,validation=validation,eta=eta)
    if persist:write(ROOT/'var/logs/finetune/status.json',state)
    replay=ROOT/'docs/verification/round-04-resume.json'
    if replay.exists():
        from training.common import read
        check=read(replay)
        if check.get('resumed') and not check.get('PASS'):
            delta=max(abs(v['after']-v['before']) for v in check['mismatches'].values())
            reproduction=ROOT/'docs/verification/round-04-reproduction.json'
            evaluation='별도 미검증' if not reproduction.exists() else read(reproduction)['gate']
            immediate=f'추가 재개 손실 비트일치 FAIL: {len(check["mismatches"])}/{check["compared_steps"]} 불일치, maxΔ={delta:.6f}. 최종 F2 평가 재현={evaluation}. '+immediate
    marker=ROOT/'var/logs/finetune/session-handoff.json'
    if marker.exists():
        from training.common import read
        handoff=read(marker)
        if handoff.get('session_ended'):
            prefix_note='Codex 세션은 종료됨. 분리된 본 학습 상태는 아래 표와 프로세스 로그로 확인; C는 본 학습 완료 후 다음 세션에서 이어받아야 함.' if stage=='B' else 'Codex 세션 종료 후 본 학습 단계가 끝남. C 최종평가·적용은 다음 세션에서 이어받아야 함.'
            immediate=prefix_note+(' '+immediate if immediate else '')
    immediate=immediate.strip()
    prefix=f'즉시 보고: {immediate}\n\n' if immediate else ''
    prefix+=f'{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-04 | 모델: GPT-6 Codex | 다음 보고 시각: {now+timedelta(minutes=30):%H:%M KST}\n\n'
    prefix+='| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |\n|---|---|---:|---|---|\n'
    for code,name in [('A','준비·시험 학습'),('B','본 학습'),('C','최종 평가·적용')]:
        status='완료' if code<stage else '진행' if code==stage else '대기'
        progress=100 if code<stage else round(step/total*100,1) if total and code==stage else 0
        content=note if code==stage else 'A→B→C 순서; 내부 검증만으로 선택' if code!='C' else '동결 평가·실제 곡은 체크포인트 1개 고정 후 마지막 1회. 아직 미실행.'
        prefix+=f'| {code} {name} | {status} | {progress}% | {eta if code==stage and eta else "완료" if code<stage else "미정"} | {content} |\n'
    detail=f'step {step}/{total}; loss={loss}; internal validation NLL={validation}; '
    detail+='재개: `& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch round04 training.workflow --resume` ; '
    detail+='상태 `var/logs/finetune/status.json`, 프로세스 `var/logs/finetune/round04-process.json`, 로그 `var/logs/finetune/`, 체크포인트 `var/models/finetune/run/last.pt`. '
    detail+='세션과 분리된 프로세스. 사용자8000 PID25300 보존, GPU순차/≤9GB, PR·merge 없음.'
    prefix+=f'| 전체 | 진행 | 미정 | {eta or "미정"} | {detail} |\n'
    (ROOT/'docs/ai/progress/ROUND-04.md').write_text(prefix,encoding='utf-8')
