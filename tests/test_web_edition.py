"""The web edition (web/): its page still fits frontend/beat.html, and its Python runs on the files the build brings."""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from backend.app.scores import importer
from tests.meter_pdf import meter_pdf

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('web_build', ROOT / 'web/build.py')
web = importlib.util.module_from_spec(spec)
spec.loader.exec_module(web)

# What Pyodide does not have fails here as it does there.
READ = '''
import json, sys
class Missing:
    def find_spec(self, name, path, target=None):
        if name.split('.')[0] in ('torch', 'librosa', 'fastapi', 'soundfile', 'pypdf', 'music21', 'pydantic'):
            raise ModuleNotFoundError(name=name)
sys.meta_path.insert(0, Missing())
sys.path.insert(0, sys.argv[1])
import job
from backend.app.practice import take
class Data:
    def to_bytes(self):
        return open(sys.argv[2], 'rb').read()
print(job.read_score(Data(), None))
'''


@pytest.fixture(scope='module')
def app(tmp_path_factory):
    """The files of app.zip, laid out as the worker unpacks them."""
    folder = tmp_path_factory.mktemp('app')
    for name in web.PYTHON:
        source, target = ROOT / f'backend/{name}.py', folder / f'backend/{name}.py'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes() if source.exists() else b'')
    data = folder / 'backend/app/scores/data'
    data.mkdir()
    for path in (ROOT / 'backend/app/scores/data').iterdir():
        (data / path.name).write_bytes(path.read_bytes())
    (folder / 'job.py').write_bytes((ROOT / 'web/job.py').read_bytes())
    return folder


def read(app, pdf):
    done = subprocess.run([sys.executable, '-X', 'utf8', '-c', READ, str(app), str(pdf)], capture_output=True, encoding='utf-8', cwd=app, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout)


def test_page_fits_and_keeps_to_its_own_site():
    page = web.index()
    assert web.POLICY in page and "connect-src 'self'" in web.POLICY
    assert not re.search(r'(?:href|src)="/', page)
    assert '이 PC에' not in page and 'beatLog"' not in page
    for name in re.findall(r'(?:href|src)="([\w-]+\.(?:css|js|svg))', page):
        assert name in web.FRONTEND + web.OWN


def test_everything_brought_is_pinned_and_has_a_license():
    for row in json.loads((ROOT / 'web/lock.json').read_text(encoding='utf-8')):
        assert row['url'].startswith('https://') and re.fullmatch(r'[0-9a-f]{64}', row['sha256'])
    brought = {name for names in web.PACKAGES.values() for name in names}
    assert brought <= {source[6:] for *_, sources in web.NOTICES for source in sources if source.startswith('wheel:')}


def test_reads_a_score_as_the_pc_does(app, tmp_path):
    pdf = tmp_path / 'score.pdf'
    meter_pdf(pdf, ['4/4', '4/4', '3/4', '4/4'])
    here, there = importer.read_pdf(pdf, retain_notation=True), read(app, pdf)
    assert there['measure_count'] == len(here['bars']) == 4
    assert there['bpm'] == here['bpm']
    assert there['score']['events'] == json.loads(json.dumps(importer.events(here)))


@pytest.mark.parametrize('method', ['RC4-128', 'AES-256'])
def test_a_locked_pdf_says_so(app, tmp_path, method):
    plain, locked = tmp_path / 'plain.pdf', tmp_path / 'locked.pdf'
    meter_pdf(plain, ['4/4'] * 4)
    writer = PdfWriter(clone_from=PdfReader(plain))
    writer.encrypt('user', 'owner', algorithm=method)
    writer.write(locked)
    assert '잠긴 PDF' in read(app, locked)['error']


def test_a_pdf_without_notes_and_a_broken_one_say_so(app, tmp_path):
    empty, broken = tmp_path / 'empty.pdf', tmp_path / 'broken.pdf'
    writer = PdfWriter()
    writer.add_blank_page(595, 842)
    writer.write(empty)
    broken.write_bytes(b'%PDF-1.7\nnothing else')
    assert '드럼 악보를 찾지 못했어요' in read(app, empty)['error']
    assert 'PDF를 읽지 못했어요' in read(app, broken)['error']
