"""Run remaining GPU comparisons strictly one process at a time."""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument('candidate', nargs='?', choices=['public08','length1024','batch1','tau04','tau06','adtof','peak08'])
args = parser.parse_args()
records_path = ROOT/'docs/verification/review-b-commands.json'
records = json.loads(records_path.read_text()) if records_path.exists() else []
for candidate in ([args.candidate] if args.candidate else ('public08', 'length1024', 'batch1', 'tau04', 'tau06', 'adtof', 'peak08')):
    started = time.perf_counter()
    command = [sys.executable, 'scripts/review_b_infer.py', candidate]
    log = ROOT/f'var/logs/review-b-{candidate}.log'
    with log.open('wb') as output:
        result = subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT)
    record = {'candidate':candidate, 'argv':command, 'exit_code':result.returncode,
              'seconds':time.perf_counter()-started, 'log':log.relative_to(ROOT).as_posix()}
    records.append(record)
    records_path.write_text(json.dumps(records, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(record), flush=True)
    if result.returncode:
        raise RuntimeError('Comparison failed; inspect local log before proceeding')
