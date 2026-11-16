$ErrorActionPreference = 'Continue'
. "$PSScriptRoot/paths.ps1"
$DrumscribePython = Join-Path (Split-Path (Split-Path (Get-Command conda.exe).Source -Parent) -Parent) 'envs/drumscribe/python.exe'
& $DrumscribePython -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128 *> "$DrumscribeRoot/var/logs/install-torch.log"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $DrumscribePython -c "import pathlib,tomllib; p=pathlib.Path('var/models/adt-str-source/pyproject.toml'); deps=tomllib.loads(p.read_text())['project']['dependencies']; pathlib.Path('var/tmp/adt-requirements.txt').write_text('\n'.join(deps))"
& $DrumscribePython -m pip install -r "$DrumscribeRoot/var/tmp/adt-requirements.txt" demucs==4.1.0 beat-this==1.1.0 music21 fastapi uvicorn python-multipart pytest httpx librosa *> "$DrumscribeRoot/var/logs/install-deps.log"
exit $LASTEXITCODE
