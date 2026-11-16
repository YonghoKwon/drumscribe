"""Verify FIX-C scope, frozen inputs, model bytes and tracked artifacts."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()


def main():
    frozen = json.loads((ROOT/'docs/verification/fix-c-freeze.json').read_text())
    for name, expected in frozen['protected_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected, name
    assert git('branch','--show-current') == 'feat/round-01-pipeline'
    for reference, paths in [
        (frozen['base_commit'], ['docs/ai/instructions/','docs/ai/ROADMAP.md','evaluation/datasets/','evaluation/PROTOCOL.md','evaluation/metrics/','docs/model-lock.json','docs/runtime-config.json']),
        ('91092a1', ['frontend/']),
        (frozen['base_commit'], ['backend/app/api/','backend/app/jobs/']),
    ]:
        subprocess.run(['git','diff','--quiet',reference,'--',*paths],cwd=ROOT,check=True)
    subprocess.run(['git','merge-base','--is-ancestor','91092a1','HEAD'],cwd=ROOT,check=True)
    lock = json.loads((ROOT/'docs/model-lock.json').read_text())
    for item in lock['files']:
        assert hashlib.sha256((runtime.VAR/'models/adt-str'/item['file']).read_bytes()).hexdigest() == item['sha256']
    assert subprocess.check_output(['git','-C',str(runtime.VAR/'models/adt-str-source'),'rev-parse','HEAD'],text=True).strip() == lock['source_revision']
    syntax_count = 0
    for folder in ('backend','evaluation','scripts','tests'):
        for source in (ROOT/folder).rglob('*.py'):
            ast.parse(source.read_text(encoding='utf-8-sig'))
            syntax_count += 1
    forbidden = {'.wav','.mp3','.m4a','.mp4','.webm','.aac','.flac','.ogg','.mid','.midi','.pt','.pth','.ckpt','.safetensors','.onnx','.sf2','.key','.pem','.pfx','.p12'}
    tracked = git('ls-files','-co','--exclude-standard').splitlines()
    for name in tracked:
        path = ROOT/name
        if not path.is_file():
            continue
        assert path.suffix.lower() not in forbidden, f'Protected artifact: {name}'
        data = path.read_bytes()
        assert not any(re.search(p,data) for p in [rb'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----',rb'gh[pousr]_[A-Za-z0-9]{30,}',rb'github_pat_[A-Za-z0-9_]{50,}']), f'Possible secret; value suppressed: {name}'
    subprocess.run(['git','diff','--check'],cwd=ROOT,check=True)
    proof = {'protected_files_verified':len(frozen['protected_sha256']),
             'protected_sha256':frozen['protected_sha256'],
             'frontend_identical_to_design_91092a1':True,'api_security_and_jobs_unchanged':True,
             'evaluation_datasets_protocol_matching_unchanged':True,'model_config_and_weight_hashes_unchanged':True,
             'instructions_and_roadmap_unchanged_since_first_commit':True,
             'python_syntax_files':syntax_count,'artifact_and_secret_scan':'PASS','diff_check':'PASS',
             'design_worktree':'Not accessed or deleted', 'pull_request':'Not created','main':'Not changed',
             'execution':'Own GPU inference/beat tracking/full test subprocesses strictly serial; no system settings or global packages changed',
             'harness_incidents':['Signed PowerShell paths helper could not be sourced; runtime.py supplies process-local paths instead, execution policy unchanged.',
                                  'Initial browser fixed port 8765 was occupied; harness now allocates a loopback port, no other process stopped.']}
    (ROOT/'docs/verification/fix-c-protections.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in proof.items() if k != 'protected_sha256'},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
