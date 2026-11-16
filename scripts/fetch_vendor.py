import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
folder = root/'frontend/vendor'
folder.mkdir(parents=True,exist_ok=True)
sources = {'opensheetmusicdisplay.min.js':'https://cdn.jsdelivr.net/npm/opensheetmusicdisplay@2.3.0/build/opensheetmusicdisplay.min.js',
           'OSMD-LICENSE.txt':'https://cdn.jsdelivr.net/npm/opensheetmusicdisplay@2.3.0/LICENSE'}
lock_path = root/'docs/vendor-lock.json'
expected = json.loads(lock_path.read_text(encoding='utf-8')) if lock_path.exists() else None
records = []
for name,url in sources.items():
    path = folder/name
    if not path.exists():
        with urlopen(url,timeout=60) as source:
            path.write_bytes(source.read())
    record = {'file':name,'url':url,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}
    if expected and record not in expected:
        raise RuntimeError('Vendor hash mismatch: '+name)
    records.append(record)
    print(name,record['bytes'],record['sha256'])
if not expected:
    lock_path.write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
