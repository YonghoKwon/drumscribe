"""CPU-only durable progress watcher preserves the session handoff banner."""
import time
from training.common import ROOT, read
from training.workflow import alive
from training.progress import update


def main():
    import msvcrt
    lock=ROOT/'var/logs/finetune/watch.lock'
    with lock.open('a+b') as guard:
        guard.seek(0);guard.write(b'1');guard.flush();guard.seek(0)
        try:msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return
        last=0;last_write=0
        while True:
            status=ROOT/'var/logs/finetune/status.json'
            process=ROOT/'var/logs/finetune/round04-process.json'
            current=read(status) if status.exists() else None
            active=process.exists() and alive(read(process)['pid'])
            if current and (status.stat().st_mtime_ns!=last or time.monotonic()-last_write>900):
                update(current['stage'],current['note'],step=current['step'],total=current['total'],loss=current['loss'],
                       validation=current['validation'],eta=current['eta'],persist=False)
                last=status.stat().st_mtime_ns;last_write=time.monotonic()
            if not active:
                if current and current['stage']=='B' and not (ROOT/'var/logs/finetune/handoff.json').exists():
                    update('B',current['note']+' 본 학습 프로세스가 종료됨. 로그를 확인해 --resume으로 재개.',
                           immediate='본 학습 프로세스 종료. 자동 진행 중으로 간주하지 말고 로그·체크포인트를 확인해야 함.',
                           step=current['step'],total=current['total'],loss=current['loss'],validation=current['validation'],persist=False)
                return
            time.sleep(10)


if __name__=='__main__':main()
