"""Run FIX-C evaluations, notation and the full suite strictly serially."""
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime
from scripts.fix_c_progress import update


def main():
    records = []
    # Browser acceptance already completed and its server exited before this runner.
    browser = json.loads((runtime.VAR/'qa/browser-proof.json').read_text())
    assert browser['real_band_mp3_upload'] and browser['mobile_viewport'] == 375
    shutil.copyfile(runtime.VAR/'qa/browser-proof.json', ROOT/'docs/verification/fix-c-browser-proof.json')
    update(3, '디자인 충돌 0건. 실제 WAV·밴드 MP3 브라우저 업로드/보정/인쇄, 375px PASS. 정규화 평가·전체 테스트 순차 실행.')
    commands = [
        ('G3', ['-m','evaluation.run','--set','drums_only']),
        ('G7', ['-m','evaluation.run','--set','drums_only','--detail']),
        ('G4', ['-m','evaluation.run','--set','band_mix']),
        ('notation-drums', ['scripts/render_evaluation.py','drums_only']),
        ('notation-band', ['scripts/render_evaluation.py','band_mix']),
        ('G1', ['-m','pytest','-q','--basetemp=var/tmp/pytest-fix-c-full']),
        ('G5', ['-m','pytest','-q','tests/test_notation.py','--basetemp=var/tmp/pytest-fix-c-notation']),
        ('G6', ['-m','pytest','-q','tests/test_e2e.py','--basetemp=var/tmp/pytest-fix-c-e2e']),
    ]
    for name, args in commands:
        log = runtime.VAR/f'logs/fix-c-{name}.log'
        started = time.perf_counter()
        timestamp = datetime.now().astimezone().isoformat()
        print('START', name, timestamp, flush=True)
        with log.open('wb') as output:
            result = subprocess.run([sys.executable, *args], cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
        record = {'check': name, 'argv': [sys.executable,*args], 'started': timestamp,
                  'seconds': time.perf_counter()-started, 'exit_code': result.returncode,
                  'log': log.relative_to(ROOT).as_posix()}
        expected = 0
        notice = f'{name} PASS.'
        if name in ('G3','G4','G7'):
            set_name = args[args.index('--set')+1]
            report = json.loads((ROOT/f'evaluation/results/{set_name}.json').read_text())
            decision = report['G7'] if name == 'G7' else report['gate']
            record.update(decision=decision, micro_f1=report['micro']['f1'])
            expected = 0 if decision == 'PASS' else 1
            notice = f'{name} {decision}: micro-F1 {report["micro"]["f1"]:.6f}. G3·G4·G7 미달을 초안으로 수용, 2026-11-16. 기준 불변.'
        records.append(record)
        (ROOT/'docs/verification/fix-c-commands.json').write_text(json.dumps({'execution':'Strictly serial subprocesses; browser server exited first', 'checks':records},indent=2)+'\n',encoding='utf-8')
        if result.returncode != expected or b'Traceback (most recent call last)' in log.read_bytes():
            update(3, name+' 실행 오류. 로그 검토 중.', name+' 재검증 실행 오류; 기준 FAIL과 구분.')
            raise RuntimeError('Unexpected result: '+name)
        if name in ('G1','G5','G6'):
            print(log.read_text(encoding='utf-8')[-500:], flush=True)
        update(3, notice, notice if name in ('G3','G4','G7') and expected else '', percent=round(100*len(records)/len(commands)))
        print('DONE', name, result.returncode, flush=True)
    shutil.copyfile(runtime.VAR/'e2e-proof.json', ROOT/'docs/verification/fix-c-e2e-proof.json')
    update(4, '게이트 재측정 완료. 최종 수치·세기별 검출률·보호 검사·push 준비.', 'G3·G4·G7 FAIL은 사용자 승인대로 초안 수용. 테스트·API·기보 성공, 상세 수치 작성 중.')


if __name__ == '__main__':
    main()
