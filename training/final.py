"""Durable C evaluation orchestration after a committed internal selection."""
import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from training.common import ROOT, read, write, digest, assert_idle
from training.progress import update


def run_task(name,args,mode,ledger):
    if name in ledger['completed']:return
    assert_idle();log=ROOT/f'var/logs/finetune/final-{name}.log'
    with log.open('ab') as stream:
        child=subprocess.Popen([sys.executable,'-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
              env={**os.environ,'DRUMSCRIBE_TRANSCRIBER':mode,'PYTHONUTF8':'1'},creationflags=subprocess.CREATE_NO_WINDOW)
        next_report=0
        while child.poll() is None:
            if time.monotonic()>=next_report:
                update('C',f'고정한1개 체크포인트 최종평가: {name}; subprocessPID{child.pid}; log `{log.relative_to(ROOT).as_posix()}`. 결과로 재선택하지 않음.')
                next_report=time.monotonic()+900
            time.sleep(5)
        if child.returncode:raise RuntimeError(f'{name} exit{child.returncode}; see{log}')
    ledger['completed'].append(name);write(ROOT/'var/logs/finetune/final-ledger.json',ledger)


def adoption():
    original=read(ROOT/'docs/verification/round-04-public-original.json')
    fine=read(ROOT/'docs/verification/round-04-public-finetuned.json')
    real=read(ROOT/'docs/verification/round-04-real.json')
    deltas={}
    for name in ('drums_only','band_mix'):
        deltas[name]=fine[name]['micro']['f1']-original[name]['micro']['f1']
    details={}
    for name,v in fine['drums_only']['detail'].items():details['G7-'+name]=v['f1']-original['drums_only']['detail'][name]['f1']
    for name,v in fine['g8']['after'].items():details['G8-'+name]=v['f1']-original['g8']['after'][name]['f1']
    for row in real:
        if row['level']==2:
            for name in ('kick','snare','hat'):
                details[f'R3-{row["song"]}-{name}']=row['after']['grid_f1'][name]['f1']-row['before']['grid_f1'][name]['f1']
        if row['song']=='cheongrok' and row['level']==2:
            for name in ('open_hat','crash','ride','tom'):
                if row['after']['grid_f1'][name]['reference']>=10:
                    details['R6-'+name]=row['after']['grid_f1'][name]['f1']-row['before']['grid_f1'][name]['f1']
            details['R6-fill']=row['after']['partitions']['fill']['micro']['f1']-row['before']['partitions']['fill']['micro']['f1']
    rules=dict(both_basic_non_decrease=all(v>=0 for v in deltas.values()),at_least_one_basic_plus_01=any(v>=.01 for v in deltas.values()),
               no_detail_drop_over_01=all(v>=-.01 for v in details.values()))
    apply=all(rules.values());config=read(ROOT/'docs/runtime-config.json')
    config['transcription_checkpoint']='finetuned' if apply else 'original';write(ROOT/'docs/runtime-config.json',config)
    result=dict(adopted=apply,rules=rules,basic_deltas=deltas,protected_item_deltas=details,policy='ROUND-04 preregistered rule, no threshold or matching changes')
    write(ROOT/'docs/verification/round-04-adoption.json',result)
    print('Default adoption decision',result,flush=True)
    return result


def main():
    frozen=['training/selection.json','docs/verification/round-04-internal.json','docs/runtime-config.json']
    subprocess.run(['git','ls-files','--error-unmatch',*frozen],check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['git','diff','--quiet','HEAD','--',*frozen],check=True)
    selection=read(ROOT/'training/selection.json')
    path=ROOT/'var/logs/finetune/final-ledger.json'
    ledger=read(path) if path.exists() else dict(selection_sha256=digest(ROOT/'training/selection.json'),started=datetime.now().isoformat(),completed=[])
    if ledger['selection_sha256']!=digest(ROOT/'training/selection.json'):raise RuntimeError('Cannot reselect after frozen evaluation began')
    write(path,ledger)
    for mode in ('original','finetuned'):
        run_task(mode+'-public',['-m','training.final_public'],mode,ledger)
    run_task('finetuned-real',['-m','training.final_real'],'finetuned',ledger)
    run_task('G5-drums',['scripts/render_evaluation.py','drums_only'],'finetuned',ledger)
    run_task('G5-band',['scripts/render_evaluation.py','band_mix'],'finetuned',ledger)
    result=adoption()
    update('C',f'최종 평가 집계 완료. 기본 적용={result["adopted"]}. 다음: G1/G2/G6/F2/F3 재현·보호 확인과 최종 보고.',
           immediate='최종 동결평가 완료; 사전규칙으로 기본 적용 여부 결정. 최종 제품 테스트·재현검사·보고가 남음.')


if __name__=='__main__':main()
