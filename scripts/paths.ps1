# Process-local paths only. Dot-source before installation, models, tests or server.
$DrumscribeRoot = Split-Path -Parent $PSScriptRoot
$env:CONDA_PKGS_DIRS = Join-Path $DrumscribeRoot 'var/cache/conda'
$env:PIP_CACHE_DIR = Join-Path $DrumscribeRoot 'var/cache/pip'
$env:TEMP = Join-Path $DrumscribeRoot 'var/tmp'
$env:TMP = $env:TEMP
$env:HF_HOME = Join-Path $DrumscribeRoot 'var/models/huggingface'
$env:TORCH_HOME = Join-Path $DrumscribeRoot 'var/models/torch'
$env:MPLCONFIGDIR = Join-Path $DrumscribeRoot 'var/cache/matplotlib'
$env:NUMBA_CACHE_DIR = Join-Path $DrumscribeRoot 'var/cache/numba'
$env:XDG_CACHE_HOME = Join-Path $DrumscribeRoot 'var/cache'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:HF_HUB_DISABLE_TELEMETRY = '1'
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = '1'
foreach ($DrumscribePath in @($env:CONDA_PKGS_DIRS, $env:PIP_CACHE_DIR, $env:TEMP, $env:HF_HOME, $env:TORCH_HOME, $env:MPLCONFIGDIR, $env:NUMBA_CACHE_DIR)) {
    New-Item -ItemType Directory -Force -Path $DrumscribePath | Out-Null
}
