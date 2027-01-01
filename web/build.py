"""Build the public tempo check: python web/build.py [folder]

Puts together frontend/, the analysis modules of backend/ and web/ into a folder any static server can
serve from any path. Everything downloaded is named in lock.json with its SHA-256; nothing else gets in.
Needs only Python's own library.
"""
import base64
import gzip
import hashlib
import html
import io
import json
from pathlib import Path
import re
import shutil
import sys
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WEB, CACHE = ROOT / 'web', ROOT / 'var/cache/pages'
TITLE = '박자 점검 · drumscribe'
ABOUT = '드럼 연주가 목표 빠르기를 잘 지켰는지 브라우저에서 바로 확인해요. 녹음과 악보는 기기 밖으로 나가지 않아요.'

# A page may use only what lies next to it. The analysis worker is held to the same rules (web/engine.mjs).
POLICY = ("default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; connect-src 'self'; "
          "style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src blob:; font-src 'self'; "
          "base-uri 'none'; form-action 'none'")

FRONTEND = '''style.css scores.css measure-map.css beat.css app-shell.css favicon.svg ui.js beat.js
timing-engine.mjs tempo-follow.mjs practice-log.mjs calibration.mjs pedals.mjs audio-session.mjs beat-report.mjs
measure-map.mjs beat-score.mjs live-engine.mjs live-worklet.mjs calibration-worklet.mjs'''.split()
OWN = 'edition.mjs engine.mjs shelf.mjs wav.mjs worker.mjs guard.js web.css'.split()
PYTHON = '''__init__ app/__init__ app/notation/__init__ app/notation/instruments app/notation/score
app/practice/__init__ app/practice/bar_timing app/practice/compare app/practice/file_alignment app/practice/score_take
app/practice/take app/practice/tempo app/scores/__init__ app/scores/articulation app/scores/engraving app/scores/importer
app/scores/interpretation app/scores/musescore4 app/scores/notation app/scores/outline app/scores/outline_printer
app/scores/tempo'''.split()

# What each set brings: files of the runtime, then packages by their name in Pyodide's lock file.
RUNTIME = ['pyodide.mjs', 'pyodide.asm.mjs', 'pyodide.asm.wasm', 'python_stdlib.zip', 'app.zip']
PACKAGES = {'analysis': ['numpy', 'scipy'], 'score': ['pdfplumber', 'pdfminer-six', 'charset-normalizer', 'fonttools']}
IMPORTS = {'pdfplumber': 'pdfplumber', 'pdfminer-six': 'pdfminer', 'charset-normalizer': 'charset_normalizer', 'fonttools': 'fontTools'}

# Name, license, home, then the texts: files of lock.json, `wheel:<package>`, or files of this repository.
NOTICES = [
    ('Pyodide 314.0.8', 'MPL-2.0', 'https://github.com/pyodide/pyodide', ['pyodide-LICENSE']),
    ('CPython 3.14.2', 'PSF-2.0', 'https://github.com/python/cpython', ['cpython-LICENSE', 'cpython-incorporated.rst']),
    ('Emscripten 5.0.3', 'MIT 또는 NCSA', 'https://github.com/emscripten-core/emscripten', ['emscripten-LICENSE']),
    ('musl', 'MIT', 'https://musl.libc.org', ['musl-COPYRIGHT']),
    ('NumPy 2.4.6', 'BSD-3-Clause 등', 'https://github.com/numpy/numpy', ['wheel:numpy']),
    ('SciPy 1.18.0', 'BSD-3-Clause 등', 'https://github.com/scipy/scipy', ['wheel:scipy']),
    ('OpenBLAS 0.3.31 · LAPACK', 'BSD-3-Clause', 'https://github.com/OpenMathLib/OpenBLAS', ['openblas-LICENSE', 'lapack-LICENSE']),
    ('pdfplumber 0.11.8', 'MIT', 'https://github.com/jsvine/pdfplumber', ['wheel:pdfplumber']),
    ('pdfminer.six 20251107', 'MIT', 'https://github.com/pdfminer/pdfminer.six', ['wheel:pdfminer-six']),
    ('charset-normalizer 3.5.2', 'MIT', 'https://github.com/jawah/charset_normalizer', ['wheel:charset-normalizer']),
    ('fontTools 4.68.0', 'MIT', 'https://github.com/fonttools/fonttools', ['wheel:fonttools']),
    ('OpenSheetMusicDisplay 2.3.0', 'BSD-3-Clause', 'https://github.com/opensheetmusicdisplay/opensheetmusicdisplay',
     ['frontend/vendor/OSMD-LICENSE.txt']),
    ('VexFlow 1.2.93 (OpenSheetMusicDisplay에 포함)', 'MIT', 'https://github.com/0xfe/vexflow', ['vexflow-LICENSE']),
    ('JSZip 3.10.2 (OpenSheetMusicDisplay에 포함)', 'MIT', 'https://github.com/Stuk/jszip', ['jszip-LICENSE.markdown']),
    ('loglevel (OpenSheetMusicDisplay에 포함)', 'MIT', 'https://github.com/pimterry/loglevel', ['loglevel-LICENSE']),
    ('typescript-collections (OpenSheetMusicDisplay에 포함)', 'MIT', 'https://github.com/basarat/typescript-collections',
     ['typescript-collections-LICENSE']),
    ('Bravura · Bravura Text 음표 모양', 'OFL-1.1', 'https://github.com/steinbergmedia/bravura', ['backend/app/scores/data/Bravura-OFL.txt']),
    ('Edwin 글자 모양', 'OFL-1.1', 'https://github.com/MuseScoreFonts/Edwin', ['backend/app/scores/data/Edwin-OFL.txt']),
    ('Tinos 글자 모양', 'OFL-1.1', 'https://github.com/googlefonts/tinos', ['backend/app/scores/data/Tinos-Regular-OFL.txt']),
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def text(path):
    """With \\n line ends, so that Windows and Linux build the same bytes."""
    return path.read_bytes().decode('utf-8').replace('\r\n', '\n')


def pinned():
    files = {}
    CACHE.mkdir(parents=True, exist_ok=True)
    for row in json.loads(text(WEB / 'lock.json')):
        path = CACHE / row['file']
        if not path.is_file() or digest(path.read_bytes()) != row['sha256']:
            with urlopen(row['url'], timeout=120) as source:
                data = source.read()
            if digest(data) != row['sha256']:
                raise SystemExit(f"{row['file']}: not the pinned file")
            path.write_bytes(data)
        files[row['file']] = path.read_bytes()
    vendor = {row['file']: row['sha256'] for row in json.loads(text(ROOT / 'docs/vendor-lock.json'))}
    for name, expected in vendor.items():
        if digest(text(ROOT / 'frontend/vendor' / name).encode()) != expected:
            raise SystemExit(f'{name}: not the pinned file')
    return files


def pack(entries):
    """A zip that comes out the same every time."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in entries:
            z.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED, 9)
    return out.getvalue()


def slim(wheel):
    """The wheel without its test suites and C headers, which only take room in a phone's memory."""
    with zipfile.ZipFile(io.BytesIO(wheel)) as z:
        return pack((n, z.read(n)) for n in z.namelist() if not n.endswith('/')
                    and 'tests' not in n.split('/') and not n.endswith(('.pxd', '.pyi', '.pyx', '.h', '.a')))


def swap(page, pairs):
    for old, new in pairs:
        if page.count(old) != 1:
            raise SystemExit(f'beat.html changed: found {page.count(old)} of {old[:70]!r}')
        page = page.replace(old, new)
    return page


def cut(page, first, last):
    start = page.index(first)
    return page[start:page.index(last, start) + len(last)]


def index():
    part = lambda name: text(WEB / 'parts' / (name + '.html'))
    page = text(ROOT / 'frontend/beat.html')
    page = re.sub(r'(href|src)="/(?=[\w-]+\.)', r'\1="', page)
    band = cut(page, '<label class="row beat-band">', '</label>')
    return swap(page, [
        ('<meta charset="utf-8">', f'<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{POLICY}">'),
        ('<title>박자 점검 · drumscribe</title>', f'<title>{TITLE}</title><meta name="description" content="{ABOUT}">'),
        ('</head>', '<link rel="stylesheet" href="web.css"><script src="guard.js"></script></head>'),
        ('<body class="beat-page">\n', '<body class="beat-page">\n<noscript><p class="error">자바스크립트를 켜야 쓸 수 있어요.</p></noscript>\n'),
        ('<a class="wordmark" href="/" aria-label="drumscribe 처음 화면">', '<a class="wordmark" href="./" aria-label="drumscribe 처음 화면">'),
        ('  ' + cut(page, '<nav aria-label="주요 화면">', '</nav>'), '  <button class="btn quiet" type="button" data-sheet="aboutSheet">안내</button>'),
        (cut(page, '  <header class="page-intro">', '</header>\n'), part('intro')),
        ('    <p id="beatTargetHint" class="hint"></p>\n', '    <p id="beatTargetHint" class="hint"></p>\n' + part('tools')),
        # The script still asks these whether to pick out the drums; nobody can say yes.
        ('    ' + band + '\n', part('shelf') + '    ' + band.replace('beat-band">', 'beat-band" hidden>') + '\n'),
        ('    ' + cut(page, '<details class="records">', '</details>') + '\n', ''),
        ('<p>밴드나 반주 소리가 섞였나요?</p><button id="unmatchedBandGo" class="btn"',
         '<p>밴드나 반주 소리가 섞이면 맞추지 못할 수 있어요. 드럼만 녹음해 보세요.</p><button id="unmatchedBandGo" class="btn" hidden'),
        ('</body>', part('dialogs') + '</body>'),
    ])


def licenses(files, wheels, client=False):
    def words(name):
        if name.startswith('wheel:'):
            with zipfile.ZipFile(io.BytesIO(files[wheels[name[6:]]])) as z:
                return '\n\n'.join(f'[{n}]\n\n' + z.read(n).decode('utf-8') for n in z.namelist()
                                   if re.search(r'(^|/)(LICEN[CS]E|COPYING)[^/]*$', n) or n.endswith('dragon4_LICENSE.txt'))
        return files[name].decode('utf-8') if name in files else text(ROOT / name)
    rows = []
    ui = [
        ('React, React DOM, Scheduler', 'MIT', 'https://github.com/facebook/react',
         ['node_modules/' + name + '/LICENSE' for name in ('react', 'react-dom', 'scheduler')]),
        ('Phosphor Icons', 'MIT', 'https://github.com/phosphor-icons/react', ['node_modules/@phosphor-icons/react/LICENSE']),
        ('Wanted Sans', 'OFL', 'https://github.com/wanteddev/wanted-sans', ['node_modules/wanted-sans/fonts/OFL.txt']),
        ('Anybody', 'OFL', 'https://github.com/Etcetera-Type-Co/Anybody', ['node_modules/@fontsource-variable/anybody/LICENSE']),
    ] if client else []
    for name, kind, home, sources in NOTICES + ui:
        body = '\n\n'.join(words(source).strip() for source in sources)
        if len(body) < 200:
            raise SystemExit(f'{name}: license text missing')
        rows.append(f'<details><summary><strong>{html.escape(name)}</strong><small>{html.escape(kind)}</small></summary>'
                    f'<pre>{html.escape(body)}\n\n{html.escape(home)}</pre></details>')
    return f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{POLICY}">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><link rel="icon" href="favicon.svg">
<title>오픈소스 라이선스 · drumscribe</title><link rel="stylesheet" href="style.css"><link rel="stylesheet" href="app-shell.css"><link rel="stylesheet" href="web.css"></head>
<body><main class="licenses"><p><a href="./">박자 점검으로</a></p><h1>오픈소스 라이선스</h1>
<p>이 페이지는 아래 소프트웨어를 함께 내려받아 써요. NumPy와 SciPy는 시험 파일과 헤더만 뺀 것이고, 나머지는 배포된 그대로예요. 글자 모양은 글꼴에서 뽑은 윤곽 자료예요. 각 항목 끝의 주소에서 원본 소스를 받을 수 있어요.</p>
{chr(10).join(rows)}
</main></body></html>
'''


def build(out, client=False):
    files = pinned()
    upstream = json.loads(files['pyodide-lock.json'])
    wheels = {}
    for name in files:
        if name.endswith('.whl'):
            wheels[re.sub(r'[-_.]+', '-', name.split('-')[0]).lower()] = name

    # ---- the tools: Python, its packages and the app's own modules
    tools = {name: files[name] for name in RUNTIME if name in files}
    app = [(f'backend/{name}.py', text(ROOT / f'backend/{name}.py') if (ROOT / f'backend/{name}.py').exists() else '') for name in PYTHON]
    app += [(f'backend/app/scores/data/{p.name}', text(p)) for p in sorted((ROOT / 'backend/app/scores/data').iterdir())]
    tools['app.zip'] = pack([('job.py', text(WEB / 'job.py')), *app])
    lock = {'info': upstream['info'], 'packages': {}}
    for names in PACKAGES.values():
        for package in names:
            name = wheels[package]
            tools[name] = slim(files[name]) if package in ('numpy', 'scipy') else files[name]
            lock['packages'][package] = {
                'name': package, 'version': name.split('-')[1], 'file_name': name, 'install_dir': 'site', 'package_type': 'package',
                'sha256': digest(tools[name]), 'imports': [IMPORTS.get(package, package)], 'unvendored_tests': False,
                'depends': ['numpy'] if package == 'scipy' else []}
    # GitHub Pages sends these packed; wheels and zips are packed already.
    row = lambda name, data: {'bytes': len(data), 'sent': len(gzip.compress(data, 6)) if name.endswith(('.mjs', '.wasm')) else len(data),
                              'integrity': 'sha256-' + base64.b64encode(hashlib.sha256(data).digest()).decode()}
    folder = 'tools-' + digest(b''.join(name.encode() + tools[name] for name in sorted(tools)))[:12]
    manifest = {'folder': folder, 'files': {name: row(name, data) for name, data in tools.items()}, 'packages': PACKAGES, 'lock': lock,
                'sets': {'base': RUNTIME, **{key: [wheels[p] for p in names] for key, names in PACKAGES.items()}}}

    # ---- the page, every address in it carrying the build it belongs to
    pages = {name: text(ROOT / 'frontend' / name) for name in FRONTEND}
    clash = set(pages) & set(OWN)
    if clash:
        raise SystemExit(f'two files want one name: {clash}')
    pages.update({name: text(WEB / name) for name in OWN})
    pages.update({'index.html': index(), 'licenses.html': licenses(files, wheels, client), 'tools.mjs': 'export const tools=' + json.dumps(manifest) + ';\n'})
    version = digest(''.join(name + pages[name] for name in sorted(pages)).encode())[:10]
    known = set(pages) | {'vendor/opensheetmusicdisplay.min.js'}

    def dated(match):
        quote, dot, name = match[1], match[2] or '', match[3]
        if name not in known:
            raise SystemExit(f'nothing in the site is called {name}')
        return f'{quote}{dot}{name}?v={version}{quote}'
    for name, page in pages.items():
        if name.endswith(('.js', '.mjs')) and name != 'tools.mjs':
            pages[name] = re.sub(r'''(['"])(\./)([\w/.-]+\.m?js)(?:\?v=[\w-]+)?\1''', dated, page)
        elif name.endswith('.html'):
            pages[name] = re.sub(r'''(?<=[f c]=)(")()([\w-]+\.(?:css|js|svg))(?:\?v=[\w-]+)?"''', dated, page)

    if out.exists():
        if not (out / 'tools.mjs').is_file():
            raise SystemExit(f'{out} is not an earlier build; not touching it')
        shutil.rmtree(out)
    (out / 'vendor').mkdir(parents=True)
    (out / folder).mkdir()
    for name, page in pages.items():
        (out / name).write_bytes(page.encode('utf-8'))
    for name in ('opensheetmusicdisplay.min.js', 'OSMD-LICENSE.txt'):
        (out / 'vendor' / name).write_bytes(text(ROOT / 'frontend/vendor' / name).encode())
    for name, data in tools.items():
        (out / folder / name).write_bytes(data)
    if client:
        ui = ROOT / 'var/web-client'
        page = text(ui / 'index.html')
        page = swap(page, [
            ('<head>', f'<head><meta http-equiv="Content-Security-Policy" content="{POLICY}"><meta name="edition" content="edition.mjs?v={version}">'),
            ('<title>drumscribe</title>', f'<title>{TITLE}</title><meta name="description" content="{ABOUT}">'),
        ])
        (out / 'index.html').rename(out / 'classic.html')
        (out / 'index.html').write_bytes(page.encode('utf-8'))
        shutil.copytree(ui / 'assets', out / 'assets')
        shutil.copyfile(ui / 'icon.svg', out / 'icon.svg')
    (out / '.nojekyll').write_bytes(b'')
    check(out)
    sent = lambda key: sum(manifest['files'][name]['sent'] for name in manifest['sets'][key]) / 1e6
    print(f'{out}\n{version}, {folder}, {sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 1e6:.1f} MB; '
          f"tools sent: base {sent('base'):.1f}, analysis {sent('analysis'):.1f}, score {sent('score'):.1f} MB")


def check(out):
    """Nothing of this PC, no address that skips the site's own path."""
    bad = re.compile(r'[A-Za-z]:[\\/](?:Users|Project)|\.ts\.net|tailscale|127\.0\.0\.1|localhost|@naver|@gmail', re.I)
    for path in out.iterdir():
        if path.suffix in ('.html', '.js', '.mjs', '.css') and path.name != 'licenses.html':
            page = path.read_text(encoding='utf-8')
            found = bad.search(page) or (path.suffix == '.html' and re.search(r'(?:href|src)="/', page)) or re.search(r'''(?:addModule|import)\(['"]/''', page)
            if found:
                raise SystemExit(f'{path.name}: {found[0]}')
    with zipfile.ZipFile(next(out.glob('tools-*/app.zip'))) as z:
        for name in z.namelist():
            if found := bad.search(z.read(name).decode('utf-8')):
                raise SystemExit(f'{name}: {found[0]}')


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / 'var/pages', client='--client' in sys.argv[2:])
