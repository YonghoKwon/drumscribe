"""Run FIX-A comparisons, GPU evaluations, notation and tests strictly serially."""
from datetime import datetime, timedelta
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime


root = runtime.ROOT
sys.stdout.reconfigure(encoding='utf-8')
parser = argparse.ArgumentParser()
parser.add_argument('--evaluations-only', action='store_true', help='Repeat only CLI evaluations from existing caches after an output fix')
args_cli = parser.parse_args()
freeze_commit = '86ba3e4'
subprocess.run(['git', 'merge-base', '--is-ancestor', freeze_commit, 'HEAD'], cwd=root, check=True)
records = []
retained = []
if args_cli.evaluations_only:
    previous = json.loads((root / 'docs/verification/fix-a-commands.json').read_text(encoding='utf-8'))
    retained = [c for c in previous['checks'] if c['check'] in ('notation-drums', 'notation-band', 'G1')]
    assert len(retained) == 3 and all(c['exit_code'] == 0 for c in retained)
for name in ('drums_only', 'band_mix'):
    for extension in ('.json', '.md'):
        source = root / f'evaluation/results/{name}_v1{extension}'
        target = root / f'evaluation/results/{name}_v1_original{extension}'
        if not target.exists():
            shutil.copyfile(source, target)


def progress(status, notice):
    now = datetime.now()
    (root / 'docs/ai/progress/ROUND-01.md').write_text(f'''즉시 보고: {notice}

{now:%Y-%m-%d %H:%M} KST | 작업명: ROUND-01-FIX-A | 모델: gpt-6.1-sol high | 다음 보고 시각: 단계 전환 또는 {now+timedelta(hours=1):%H:%M} KST 이전

| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |
|---|---|---:|---|---|
| 지시서 보존 | 완료 | 100% | 13:42 | ea81ae9, 보호 지시서 해시 불변. |
| 1 매핑 수정 | 완료 | 100% | 13:49 | Roland 22개 pitch, ADT 26/26 일치. 원 MIDI 정답 및 합성 수정. |
| 2 세트 재구성 | 완료 | 100% | 13:51 | 분류 398309c, frozen manifest/정답 86ba3e4를 추론 전에 커밋·push. 5키트20곡/합성8곡. |
| 3 사용자 결정 | 참고 열만 구현 | 해당 없음 | 사용자 일정 | velocity ≥32는 게이트에 적용하지 않음. |
| 4 재측정·보고 | {status} | {min(95, 10+len(records)*7)}% | 14:20 | 비교군 재집계·GPU 평가·기보·전체 테스트 순차. {len(records)}개 명령 완료. |
| 전체 | 진행 | {min(95, 65+len(records)*2)}% | 14:20 | 정확도 미달 수용은 사용자 결정. PR/병합 없음. |
''', encoding='utf-8')


def save():
    (root / 'docs/verification/fix-a-commands.json').write_text(json.dumps({
        'cwd': str(root), 'freeze_commit': freeze_commit,
        'execution': 'Strictly serial subprocesses; no concurrent GPU evaluation or full tests',
        'checks': records + retained,
    }, indent=2) + '\n', encoding='utf-8')


commands = [
    ('v1-drums', ['-m', 'evaluation.run', '--set', 'drums_only_v1', '--cache-only']),
    ('v1-band', ['-m', 'evaluation.run', '--set', 'band_mix_v1', '--cache-only']),
    ('v1-remapped-drums', ['-m', 'evaluation.run', '--set', 'drums_only_v1_remapped', '--cache-only']),
    ('v1-remapped-band', ['-m', 'evaluation.run', '--set', 'band_mix_v1_remapped', '--cache-only']),
    ('G3', ['-m', 'evaluation.run', '--set', 'drums_only']),
    ('G7', ['-m', 'evaluation.run', '--set', 'drums_only', '--detail']),
    ('G4', ['-m', 'evaluation.run', '--set', 'band_mix']),
    ('notation-drums', ['scripts/render_evaluation.py', 'drums_only']),
    ('notation-band', ['scripts/render_evaluation.py', 'band_mix']),
    ('G1', ['-m', 'pytest', '-q', '--basetemp=var/tmp/pytest-fix-a-full']),
]
if args_cli.evaluations_only:
    commands = commands[:7]
for name, args in commands:
    progress(name + ' 실행 중', 'FIX-A 재측정 진행 중. 임계값·±50ms·일대일 매칭 고정. 정확도 FAIL은 그대로 보고.')
    log = runtime.VAR / f'logs/fix-a-{name}.log'
    started = time.perf_counter()
    timestamp = datetime.now().astimezone().isoformat()
    print('START', name, timestamp, flush=True)
    with log.open('wb') as output:
        result = subprocess.run([sys.executable, *args], cwd=root, stdout=output, stderr=subprocess.STDOUT,
                                env={**os.environ, 'PYTHONUTF8': '1'})
    record = {'check': name, 'argv': [sys.executable, *args], 'started': timestamp,
              'seconds': time.perf_counter()-started, 'exit_code': result.returncode,
              'log': log.relative_to(root).as_posix()}
    notice = name + ' 완료.'
    if b'Traceback (most recent call last)' in log.read_bytes():
        record['execution_error'] = True
        records.append(record)
        save()
        progress(name + ' 실행 오류', name + ' traceback 확인. 게이트 FAIL과 실행 오류를 구분해 보고.')
        raise RuntimeError('Evaluation execution error: ' + name)
    if args[:2] == ['-m', 'evaluation.run'] and result.returncode in (0, 1):
        set_name = args[args.index('--set')+1]
        report = json.loads((root / f'evaluation/results/{set_name}.json').read_text(encoding='utf-8'))
        gate = report['G7'] if '--detail' in args else report['gate']
        assert result.returncode == (0 if gate == 'PASS' else 1)
        record['decision'] = gate
        record['micro_f1'] = report['micro']['f1']
        notice = f'{name} {gate}: micro-F1 {report["micro"]["f1"]:.6f}. 기준 변경 없음; 정확도 미달 수용은 사용자 결정.'
    elif result.returncode != 0:
        records.append(record)
        save()
        progress(name + ' 중단', name + ' 실행 오류. 저장소 로그 확인 필요.')
        raise RuntimeError('Command failed: ' + name)
    records.append(record)
    save()
    progress(name + ' 완료', notice)
    print('DONE', name, result.returncode, f'{record["seconds"]:.3f}s', notice, flush=True)
progress('재측정 완료·결과 작성 중', 'FIX-A 재측정 및 전체 테스트 완료. 정확도 FAIL은 기준을 유지해 결과 파일에 기록 중.')
print('All serial checks completed.', flush=True)
