"""All writable runtime state lives under this checkout."""
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
VAR = ROOT / 'var'
for key, relative in {
    'HF_HOME': 'models/huggingface', 'TORCH_HOME': 'models/torch',
    'MPLCONFIGDIR': 'cache/matplotlib', 'NUMBA_CACHE_DIR': 'cache/numba',
    'XDG_CACHE_HOME': 'cache', 'TEMP': 'tmp', 'TMP': 'tmp',
}.items():
    path = VAR / relative
    path.mkdir(parents=True, exist_ok=True)
    os.environ[key] = str(path)
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'
os.environ['WANDB_MODE'] = 'disabled'
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
# Process-local only; required by ffmpeg consumers and conda DLL discovery.
BIN = Path(sys.prefix) / 'Library/bin'
os.environ['PATH'] = str(BIN) + os.pathsep + os.environ.get('PATH', '')
if sys.platform == 'win32' and BIN.is_dir():
    _dll_directory = os.add_dll_directory(str(BIN))

FFMPEG = str(BIN / 'ffmpeg.exe') if (BIN / 'ffmpeg.exe').is_file() else shutil.which('ffmpeg') or 'ffmpeg'


def device():
    if os.environ.get('CUDA_VISIBLE_DEVICES') == '':
        return 'cpu'
    import torch
    return 'cuda' if torch.cuda.is_available() else 'cpu'
