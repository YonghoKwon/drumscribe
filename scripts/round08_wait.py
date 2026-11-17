"""After tuning is complete, poll PREP every ten minutes for at most 3h."""
import time
from datetime import datetime,timezone
from scripts.round08_common import *

def main():
    started=time.monotonic();checks=[]
    for attempt in range(19):
        if attempt:
            remaining=started+attempt*600-time.monotonic()
            if remaining>0:time.sleep(remaining)
        exists=DONE.is_file()
        checks.append(dict(at=datetime.now(timezone.utc).isoformat(),elapsed_seconds=time.monotonic()-started,exists=exists))
        write(OUT/'prep-wait.json',dict(checks=checks,ready=exists,max_hours=3,interval_minutes=10))
        if exists:
            progress('PREP 완료 확인','완료 표식 확인. 다음: freeze 장부·SHA 대조 후 확인용 캠페인 1회. 아직 확인용 실행 전.')
            print('PREP_READY',flush=True);return
        if attempt%3==0:progress('PREP 대기',f'다른 작업 완료. PREP 대기 {attempt*10}분, 10분 간격·최대3시간. 확인용 아직 미사용.')
        print('PREP_PENDING',attempt*10,'minutes',flush=True)
    progress('PREP 대기 종료','3시간 동안 완료 표식 없음. 확인용 미실행으로 결과 작성. 재개 시 확인용 미사용 장부와 freeze를 확인할 것.')
    print('PREP_TIMEOUT_NO_CONFIRMATION',flush=True)

if __name__=='__main__':main()
