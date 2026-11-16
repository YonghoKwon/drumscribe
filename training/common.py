import hashlib
import json
from pathlib import Path
from backend.app import runtime

ROOT = runtime.ROOT
SOURCE = runtime.VAR / 'models/adt-str-source'
BASE = runtime.VAR / 'models/adt-str/setting-tau-0.8'
DATA = ROOT / 'evaluation/datasets/finetune'
CONFIG = ROOT / 'training/round04.json'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block := stream.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def order(value):
    return hashlib.sha256(('ROUND-04:' + value).encode()).hexdigest()


def assert_idle():
    # Never kill or change the user's server. Yield between GPU units of work.
    import time
    while True:
        active = []
        for path in (runtime.VAR / 'jobs').glob('*/state.json'):
            try:
                if read(path).get('status') in ('queued', 'running', 'uploading'):
                    active.append(path.parent.name)
            except (OSError, ValueError):
                continue
        if not active:
            return
        print('Yielding GPU to user jobs: ' + ','.join(active), flush=True)
        time.sleep(5)
