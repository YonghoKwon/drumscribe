"""Verify the exact README one-line launch without changing system settings."""
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime

with (runtime.VAR/'logs/review-a-server.log').open('wb') as log:
    command = [sys.executable, '-m', 'backend.app']
    server = subprocess.Popen(command, cwd=ROOT, stdout=log, stderr=log,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        for _ in range(100):
            if server.poll() is not None:
                raise RuntimeError('README server exited; inspect local log')
            try:
                with urlopen('http://127.0.0.1:8000/health', timeout=1) as response:
                    status, body = response.status, json.load(response)
                break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError('README server did not become healthy')
        proof = {'argv': command, 'http_status': status, 'body': body, 'tests_log': 'var/logs/review-a-tests.log'}
        (ROOT/'docs/verification/review-b-health.json').write_text(json.dumps(proof, indent=2)+'\n', encoding='utf-8')
        print(json.dumps(proof))
    finally:
        server.terminate()
        server.wait(timeout=20)
