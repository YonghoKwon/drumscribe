import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
subprocess.run([sys.executable, '-m', 'pip', 'check'], check=True)
frozen = subprocess.check_output([sys.executable, '-m', 'pip', 'freeze'], text=True)
(root / 'requirements-lock.txt').write_text('--extra-index-url https://download.pytorch.org/whl/cu128\n' + frozen, encoding='utf-8')
conda = Path(sys.prefix).parents[1] / 'Scripts/conda.exe'
explicit = subprocess.check_output([str(conda), 'list', '-n', 'drumscribe', '--explicit'], text=True)
(root / 'conda-win-64.lock.txt').write_text(explicit, encoding='utf-8')
print(json.dumps({'python': sys.version, 'pip_distributions': len(frozen.splitlines()), 'conda_lock': 'conda-win-64.lock.txt'}))
