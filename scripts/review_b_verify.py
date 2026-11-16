"""Final serial verification plus protected-file and artifact checks."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime


def main():
    records = []
    commands = [
        ['-m','evaluation.run','--set','drums_only','--cache-only'],
        ['-m','evaluation.run','--set','band_mix','--cache-only'],
        ['-m','evaluation.run','--set','drums_only','--detail','--cache-only'],
        ['-m','pytest','-q','tests/test_metrics.py','tests/test_mapping.py','tests/test_dataset.py','tests/test_notation.py','--basetemp=var/tmp/pytest-review-b-final'],
        ['scripts/review_b_report.py'],
    ]
    for i, args in enumerate(commands):
        log = runtime.VAR/f'logs/review-b-final-{i}.log'
        started = time.perf_counter()
        with log.open('wb') as output:
            result = subprocess.run([sys.executable,*args], cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
        records.append({'argv':[sys.executable,*args], 'exit_code':result.returncode, 'seconds':time.perf_counter()-started, 'log':log.relative_to(ROOT).as_posix()})
        assert result.returncode == (1 if i<3 else 0), f'Unexpected outcome; inspect {log}'
    assert subprocess.check_output(['git','branch','--show-current'],cwd=ROOT,text=True).strip() == 'feat/round-01-pipeline'
    subprocess.run(['git','diff','--quiet','e0ae2f0','--','docs/ai/instructions/'],cwd=ROOT,check=True)
    subprocess.run(['git','diff','--quiet','e74326d','--','evaluation/datasets/','evaluation/PROTOCOL.md','evaluation/metrics/','backend/app/pipeline/transcribe.py','docs/runtime-config.json','docs/model-lock.json'],cwd=ROOT,check=True)
    for path in ('backend','evaluation','scripts','tests'):
        for source in (ROOT/path).rglob('*.py'):
            ast.parse(source.read_text(encoding='utf-8-sig'))
    forbidden = {'.wav','.mp3','.m4a','.mp4','.webm','.aac','.flac','.ogg','.mid','.midi','.pt','.pth','.ckpt','.safetensors','.onnx','.sf2','.key','.pem','.pfx','.p12'}
    names = subprocess.check_output(['git','ls-files','-co','--exclude-standard'],cwd=ROOT,text=True).splitlines()
    for name in names:
        path = ROOT/name
        if not path.is_file():
            continue
        assert path.suffix.lower() not in forbidden, f'Protected artifact: {name}'
        data = path.read_bytes()
        assert not any(re.search(pattern,data) for pattern in [rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----',rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}']), f'Possible secret; value suppressed: {name}'
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    proof = {'checks':records, 'instructions_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'docs/ai/instructions').glob('*.md')},
             'unchanged': ['instruction files after e0ae2f0','frozen datasets','original protocol','matching metrics','production transcriber','runtime/model configs'],
             'syntax':'PASS','artifact_and_secret_scan':'PASS','diff_check':'PASS','GPU_policy':'Serial subprocess comparisons; full suite only in A before B inference. Final selected regression tests run after B inference.'}
    (ROOT/'docs/verification/review-b-final.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
    print('Final REVIEW-B verification completed')


if __name__ == '__main__':
    main()
