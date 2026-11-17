"""Poll only the completion marker every ten minutes, for at most two hours.

Call after all other work is finished. Each invocation is nonblocking; a
persisted due time prevents premature filesystem polls or a restarted timeout.
"""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from scripts.round14_common import OUT,write,load,progress

DONE=Path('C:/Project/drumscribe/var/real/talkfile-prep-done.json')


def main():
    state_path=OUT/'prep-wait.json';now=datetime.now(timezone.utc)
    state=load(state_path) if state_path.exists() else dict(started_at=now.isoformat(),checks=[])
    started=datetime.fromisoformat(state['started_at']);deadline=started+timedelta(hours=2)
    due=datetime.fromisoformat(state['checks'][-1]['at'])+timedelta(minutes=10) if state['checks'] else now
    if state.get('status') in ('ready','timeout'):print(state,flush=True);return
    if now<due:
        print(dict(status='waiting',seconds_until_next_check=(due-now).total_seconds(),deadline=deadline.isoformat()),flush=True);return
    ready=DONE.is_file()  # Never list or open talkfile-ref here.
    state['checks'].append(dict(at=now.isoformat(),marker_exists=ready))
    state['status']='ready' if ready else 'timeout' if now>=deadline else 'waiting'
    write(state_path,state)
    if ready:progress('PREP 표식 확인','구현·나머지 검증 완료 뒤 완료 표식 존재 확인. 아직 정답 폴더 미열람.','M2 원자적 시작 기록 후 한 번 비교')
    elif state['status']=='timeout':progress('PREP 대기 종료','10분 간격 최대 2시간 대기 완료, PREP 표식 없음. 정답 미열람, M2 미검증.','M2 없이 최종 보고')
    elif len(state['checks'])%3==1:progress('PREP 대기','나머지 검증 완료. 완료 표식 없음, 10분 간격 최대 2시간 대기 중. 정답 미열람.','다음 10분 점검')
    print(state,flush=True)


if __name__=='__main__':main()
