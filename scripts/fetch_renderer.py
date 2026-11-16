"""Keep the official portable FluidSynth release entirely in repository var/."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

root = Path(__file__).resolve().parents[1]
version = 'v2.6.2'
asset_name = f'fluidsynth-{version}-win10-x64-cpp11.zip'
lock_path = root / 'docs/render-lock.json'
if lock_path.exists():
    lock = json.loads(lock_path.read_text(encoding='utf-8'))
else:
    with urlopen(f'https://api.github.com/repos/FluidSynth/fluidsynth/releases/tags/{version}',timeout=60) as response:
        release = json.load(response)
    asset = next(x for x in release['assets'] if x['name']==asset_name)
    lock = {'version':version,'url':asset['browser_download_url'],'sha256':asset['digest'].removeprefix('sha256:')}
target = root / 'var/tools' / asset_name
target.parent.mkdir(parents=True,exist_ok=True)
if not target.exists():
    with urlopen(lock['url'],timeout=120) as response:
        target.write_bytes(response.read())
if hashlib.sha256(target.read_bytes()).hexdigest() != lock['sha256']:
    raise RuntimeError('FluidSynth release digest mismatch')
destination = root / 'var/tools/fluidsynth'
destination.mkdir(parents=True,exist_ok=True)
with ZipFile(target) as archive:
    for name in archive.namelist():
        if not (destination / name).resolve().is_relative_to(destination.resolve()):
            raise RuntimeError('Archive path escapes runtime folder')
    archive.extractall(destination)
if not lock_path.exists():
    lock_path.write_text(json.dumps(lock,indent=2)+'\n',encoding='utf-8')
print('Verified portable FluidSynth',version,'at',destination)
