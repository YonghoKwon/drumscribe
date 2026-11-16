import csv
import io
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile
from remote_zip import RemoteZipFile

root = Path(__file__).resolve().parents[1]
destination = root / 'evaluation/datasets/egmd/downloads'
destination.mkdir(parents=True, exist_ok=True)
url = 'https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/'
metadata = destination / 'e-gmd-v1.0.0.csv'
if not metadata.exists():
    with urlopen(url + metadata.name, timeout=120) as response:
        metadata.write_bytes(response.read())
rows = list(csv.DictReader(io.StringIO(metadata.read_text())))
print('rows', len(rows), 'first', rows[0], flush=True)
remote = RemoteZipFile(url + 'e-gmd-v1.0.0.zip')
with ZipFile(remote) as archive:
    print('archive_bytes', remote.length, 'directory_download_bytes', remote.downloaded, flush=True)
    print('first_members', archive.namelist()[:8], flush=True)
    # A fixed, non-evaluation smoke input: first metadata row only.
    row = rows[0]
    for field in ('midi_filename', 'audio_filename'):
        name = 'e-gmd-v1.0.0/' + row[field]
        target = destination / Path(name).name
        target.write_bytes(archive.read(name))
        print('smoke', str(target.relative_to(root)), target.stat().st_size, flush=True)
star = root / 'evaluation/datasets/star/downloads/STAR_Drums_preview.zip'
if star.exists():
    try:
        with ZipFile(star) as archive:
            print('star_members', '\n'.join(archive.namelist()[:100]), flush=True)
    except Exception as exc:
        print('star download not ready:', type(exc).__name__, flush=True)
