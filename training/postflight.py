"""Sequential product, reproducibility and restoration checks after frozen evaluation."""
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from training.common import ROOT,read,write,assert_idle
from training.progress import update


def main():
    assert (ROOT/'docs/verification/round-04-adoption.json').is_file()
    tasks=[('pytest',['-m','pytest','-q','--basetemp=var/tmp/round04-pytest','--junitxml=var/logs/finetune/pytest.xml']),
           ('reproduction',['-m','training.reproduce','evaluation']),
           ('restore-original',['-m','training.reproduce','original']),
           ('restore-missing',['-m','training.reproduce','missing']),
           ('health',['-m','training.health']),('leakage',['-m','training.leakage']),('protections',['-m','training.protect'])]
    ledger=[]
    for name,args in tasks:
        assert_idle();log=ROOT/f'var/logs/finetune/postflight-{name}.log'
        update('C',f'최종 선택 고정 유지. 제품·재현·되돌리기 검사: {name}; log `{log.relative_to(ROOT).as_posix()}`.')
        with log.open('wb') as stream:
            child=subprocess.Popen([sys.executable,'-u',*args],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,
                env={**os.environ,'PYTHONUTF8':'1'},creationflags=subprocess.CREATE_NO_WINDOW)
            next_report=time.monotonic()+900
            while child.poll() is None:
                if time.monotonic()>=next_report:
                    update('C',f'제품·재현·되돌리기 검사 {name} 계속; PID{child.pid}; log `{log.relative_to(ROOT).as_posix()}`.')
                    next_report=time.monotonic()+900
                time.sleep(5)
        ledger.append(dict(name=name,exit_code=child.returncode,log=log.relative_to(ROOT).as_posix()))
        write(ROOT/'docs/verification/round-04-postflight.json',ledger)
        print(name,'exit',child.returncode,flush=True)
    os.environ['DRUMSCRIBE_TRANSCRIBER']='finetuned'
    from evaluation.cache import cache_directory
    from backend.app.notation.score import measure_errors
    notation=[]
    for name in ('drums_only','band_mix'):
        manifest=read(ROOT/f'evaluation/datasets/{name}.json')
        directory=cache_directory(manifest,name)
        for item in manifest['tracks']:
            path=directory/(item['id']+'.musicxml')
            errors=measure_errors(path)
            notation.append(dict(set=name,id=item['id'],errors=errors,measures=len(ET.parse(path).getroot().findall('.//part/measure'))))
    for song in ('shutdown','cheongrok'):
        for level in (1,2):
            path=ROOT/f'var/real/{song}/lv{level}/round04-final/score.musicxml'
            notation.append(dict(song=song,level=level,errors=measure_errors(path),measures=len(ET.parse(path).getroot().findall('.//part/measure'))))
    write(ROOT/'docs/verification/round-04-notation.json',dict(gate='PASS' if all(not x['errors'] for x in notation) else 'FAIL',scores=notation,total_errors=sum(len(x['errors']) for x in notation)))
    suites=ET.parse(ROOT/'var/logs/finetune/pytest.xml').getroot()
    counts={key:sum(int(s.get(key,0)) for s in suites.iter('testsuite')) for key in ('tests','failures','errors','skipped')}
    write(ROOT/'docs/verification/round-04-tests.json',dict(gate='PASS' if not counts['failures'] and not counts['errors'] else 'FAIL',**counts,command=tasks[0][1],exit_code=ledger[0]['exit_code']))
    write(ROOT/'docs/verification/round-04-e2e.json',read(ROOT/'var/e2e-proof.json'))
    update('C','제품·재현·되돌리기 검사 종료. 각 exit code/측정 게이트를 최종 문서로 정리하고 commit/push해야 함.',immediate='검사 완료. 정확도 및 재현 FAIL은 측정값 그대로 보고; 기본 적용 규칙 재선택 없음.')


if __name__=='__main__':main()
