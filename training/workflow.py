"""Detached, restartable B controller. Stops before any frozen evaluation access."""
import argparse
import gc
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from training.common import ROOT, DATA, CONFIG, read, write, digest
from training.progress import update


def alive(pid):
    import ctypes
    handle=ctypes.windll.kernel32.OpenProcess(0x1000,False,pid)
    if not handle:return False
    code=ctypes.c_ulong();ctypes.windll.kernel32.GetExitCodeProcess(handle,ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(handle)
    return code.value==259


def wait_data():
    path=ROOT/'var/logs/finetune/training-data-process.json'
    next_report=0
    while path.exists() and alive(read(path)['pid']):
        if time.monotonic()>=next_report:
            count=len(read(DATA/'downloads/integrity.json'))
            update('B',f'분리 프로세스 데이터 다운로드 진행: 검증된 파일 {count}/3792. 로그 `{read(path)["log"]}`; GPU 대기. 다음 자동 진행: 전체 무결성 확인→stem 준비→본 학습.',
                   immediate='A 실측: 0.1095초/optimizer step, reserved1.621GB/allocated1.418GB; 계획21664steps/20.006h×3상당/optimizer0.659h. 압축E-GMD4.442GB; 다운로드·stem·검증 시간 별도. 동결 평가 미사용.')
            next_report=time.monotonic()+900
        time.sleep(10)
    summary=DATA/'downloads/summary.json'
    if not summary.exists() or not read(summary).get('complete'):
        subprocess.run([sys.executable,'-u','-m','training.prepare','download'],check=True,cwd=ROOT)


def main(resume):
    import msvcrt
    lock=ROOT/'var/logs/finetune/workflow.lock';lock.parent.mkdir(parents=True,exist_ok=True)
    with lock.open('a+b') as guard:
        guard.seek(0);guard.write(b'1');guard.flush();guard.seek(0)
        try:msvcrt.locking(guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise RuntimeError('Another ROUND-04 workflow is active; inspect process JSON/logs instead of starting a second GPU job')
        wait_data()
        backing=ROOT/'training/backing.json'
        next_report=0
        while True:
            tracked=backing.exists() and subprocess.run(['git','ls-files','--error-unmatch','training/backing.json'],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
            if tracked:break
            process=ROOT/'var/logs/finetune/backing-data-process.json'
            if not backing.exists() and (not process.exists() or not alive(read(process)['pid'])):
                raise RuntimeError('STAR backing preparation failed; inspect backing-data log before resume')
            if time.monotonic()>=next_report:
                update('B','E-GMD 준비 완료. 별도 STAR 반주 목록 생성·커밋 장벽 대기. `training/backing.json`을 검토해 커밋·푸시한 뒤 자동 진행. GPU 작업 없음.',
                       immediate='본 학습 전 반주곡도 평가곡/내부검증곡과 분리하여 커밋 고정해야 함. 동결 평가 미사용.')
                next_report=time.monotonic()+900
            time.sleep(10)
        subprocess.run(['git','ls-files','--error-unmatch','training/backing.json'],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(['git','diff','--quiet','HEAD','--','training/manifest.json','training/backing.json','training/round04.json'],check=True)
        from training.materialize import prepare, stems
        if not (DATA/'downloads/pairs.json').exists():
            from training.audit import main as audit
            audit()
            update('B','다운로드 완료. 전체 source SHA 검증과 CPU 음원 준비 후 고정 htdemucs stem 쌍 생성 중. GPU 작업 순차.')
            prepare();stems()
        from training.train import run
        smoke=read(ROOT/'docs/verification/round-04-smoke.json')
        cfg=read(CONFIG);budget=24*3600
        source=read(ROOT/'training/manifest.json')
        planned=math.ceil(sum(len(t.get('allowed_chunks',range(math.ceil(t['duration']/2.56)))) for t in source['tracks'] if t['partition']=='train')*cfg['epochs']/cfg['gradient_accumulation'])
        steps=min(planned,int(budget*.75/max(smoke['smoke']['seconds_per_step'],1e-6)))
        results=[]
        for attempt in range(3):
            path=ROOT/f'var/models/finetune/run{attempt or ""}/result.json'
            if path.exists():result=read(path)
            else:result=run(resume=resume,max_steps=steps,attempt=attempt)
            results.append(result)
            import torch
            gc.collect();torch.cuda.empty_cache()
            if result['best_nll']<result['baseline_nll']:
                break
        result=results[-1]
        improved=result['best_nll']<result['baseline_nll']
        status=dict(training_complete=True,improved=improved,attempts=len(results),
                    best_internal_nll=result['best_nll'],original_internal_nll=result['baseline_nll'],
                    checkpoint=f'var/models/finetune/run{result["attempt"] or ""}/best' if improved else None,
                    checkpoint_sha256=result['model_sha256'],next='C internal-only postprocessing comparison, commit selected checkpoint/config, then one frozen evaluation pass; no evaluation has run')
        write(ROOT/'var/logs/finetune/handoff.json',status)
        update('C' if improved else 'B',
               f'본 학습 종료; baselineNLL={result["baseline_nll"]:.6f}, bestNLL={result["best_nll"]:.6f}. `var/logs/finetune/handoff.json` 확인. C는 다음 세션에서 내부 후처리 비교→체크포인트1개 커밋 고정→최종1회 평가.',
               immediate='분리 프로세스 본 학습 종료. C 최종 평가·적용은 아직 실행하지 않음; 기본 모델 원본 유지. 다음 세션이 진행 파일·handoff·로그로 이어받아야 함.' if improved else '원본 대비 내부 검증 개선 없음: 초기+설정2회 모두 종료. 실험 중단; 동결 평가 미사용; 기본 원본 유지.',
               step=0 if improved else result['step'],total=1 if improved else result['total'],loss=result['last10_loss'],validation=result['best_nll'])
        print(status,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--resume',action='store_true');a=p.parse_args()
    try:main(a.resume)
    except Exception as e:
        update('B',f'프로세스 중단: {type(e).__name__}: {e}. 로그에서 원인을 확인하고 같은 --resume 명령으로 이어받기.',immediate='본 학습 워크플로 오류; 최종 평가 미실행. 원본 기본값 유지, 사용자8000 보존.');raise
