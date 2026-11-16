"""Finish the documented checks serially; failed accuracy gates stay failed."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime

instruction = runtime.ROOT/'docs/ai/instructions/ROUND-01.md'
expected = 'E767D8B356B8661244C85F04C4ED18FA17E76D209202F5E5A2E34CA74E5C034A'
assert hashlib.sha256(instruction.read_bytes()).hexdigest().upper()==expected
records = []
commands = [
    ('G3',['-m','evaluation.run','--set','drums_only'],1),
    ('G4',['-m','evaluation.run','--set','band_mix'],1),
    ('G7',['-m','evaluation.run','--set','drums_only','--detail'],1),
    ('G5',['-m','pytest','-q','tests/test_notation.py'],0),
    ('G6',['-m','pytest','-q','tests/test_e2e.py'],0),
    ('CLI',['-m','backend.app.pipeline','var/tmp/smoke-10s.wav','--output','var/qa/cli-events.json'],0),
    ('dependencies',['-m','pip','check'],0),
]
for name,args,expected_exit in commands:
    started = time.perf_counter()
    log = runtime.VAR/f'logs/final-{name}.log'
    with log.open('wb') as output:
        result = subprocess.run([sys.executable,*args],cwd=runtime.ROOT,stdout=output,stderr=subprocess.STDOUT)
    records.append({'check':name,'argv':[sys.executable,*args],'exit_code':result.returncode,
                    'expected_exit_code':expected_exit,'seconds':time.perf_counter()-started,
                    'log':log.relative_to(runtime.ROOT).as_posix()})
    print(name,'exit',result.returncode,'expected',expected_exit,flush=True)
    if result.returncode != expected_exit:
        raise RuntimeError('Unexpected check outcome; inspect repository-local log: '+str(log))
for directory in ('backend','evaluation','scripts','tests'):
    for path in (runtime.ROOT/directory).rglob('*.py'):
        ast.parse(path.read_text(encoding='utf-8-sig'),filename=str(path))
subprocess.run(['git','diff','--check'],cwd=runtime.ROOT,check=True)
files = subprocess.check_output(['git','ls-files','-co','--exclude-standard'],cwd=runtime.ROOT,text=True).splitlines()
for name in files:
    path = runtime.ROOT/name
    if not path.is_file():
        continue
    if path.suffix.lower() in {'.wav','.mp3','.m4a','.flac','.midi','.mid','.pt','.pth','.ckpt','.safetensors','.onnx','.key','.pem','.pfx','.p12'}:
        raise RuntimeError('Protected artifact would be versioned: '+name)
    data = path.read_bytes()
    patterns = [rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----',
                rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}']
    if any(re.search(pattern,data) for pattern in patterns):
        raise RuntimeError('Possible secret detected; value suppressed. File: '+name)
proof = runtime.ROOT/'docs/verification'
proof.mkdir(parents=True,exist_ok=True)
(proof/'commands.json').write_text(json.dumps({'cwd':str(runtime.ROOT),'checks':records,
     'G1_log':'var/logs/pytest-full-final.log','instruction_sha256':expected,
     'python_syntax':'PASS','git_diff_check':'PASS','protected_artifact_scan':'PASS'},indent=2)+'\n',encoding='utf-8')
for source,target in ((runtime.VAR/'e2e-proof.json',proof/'e2e-proof.json'),
                      (runtime.VAR/'qa/browser-proof.json',proof/'browser-proof.json')):
    target.write_bytes(source.read_bytes())
print('Verification evidence saved; accuracy failures were preserved.',flush=True)
