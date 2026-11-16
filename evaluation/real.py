"""Local-only reference preparation. Copyrighted derivatives never leave var/real.

Usage: python -m evaluation.real prepare cheongrok
The score transcription itself is reviewed and frozen independently of predictions.
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('C:/Users/ho270/OneDrive/바탕 화면')
SOURCES = {
    'cheongrok': ('이츠(its)_-_청록_Lv{level}.pdf', "이츠(It's) - 청록 Lv{level}ㅣ드럼커버ㅣDrum coverㅣ쉬운드럼악보.mp4"),
    'shutdown': ('터치드(Touched)_-_Shut_down_Lv{level}.pdf', '터치드(Touched) - Shut down Lv{level}ㅣ드럼커버ㅣDrum coverㅣ쉬운드럼악보.mp4'),
}

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def write(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def digest(path):
    return hashlib.file_digest(Path(path).open('rb'), 'sha256').hexdigest()

def prepare(song):
    import fitz
    from backend.app import runtime
    out = ROOT / 'var/real' / song
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for level in (1, 2):
        dest = out / f'lv{level}'
        dest.mkdir(exist_ok=True)
        pdf_path = BASE / '드럼 악보/악보_열드럼' / SOURCES[song][0].format(level=level)
        with fitz.open(pdf_path) as pdf:
            for i, page in enumerate(pdf):
                page.get_pixmap(matrix=fitz.Matrix(2, 2)).save(dest / f'page-{i+1}.png')
                (dest / f'page-{i+1}.txt').write_text(page.get_text(), encoding='utf-8')
            records.append(dict(level=level, kind='pdf', path=str(pdf_path), sha256=digest(pdf_path), pages=len(pdf)))
        video = BASE / '드럼 영상/합주용 영상' / SOURCES[song][1].format(level=level)
        probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'quiet', '-show_format', '-show_streams', '-of', 'json', str(video)]))
        write(out / f'lv{level}.probe.json', probe)
        records.append(dict(level=level, kind='video', path=str(video), sha256=digest(video), duration=float(probe['format']['duration'])))
        wav = out / f'lv{level}.wav'
        if not wav.exists():
            subprocess.run(['ffmpeg', '-v', 'error', '-i', str(video), '-vn', '-ac', '2', '-ar', '44100', str(wav)], check=True)
        for t in (0, 5, 10, 30, 60, 120, 180, 210):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(video), '-frames:v', '1', str(dest / f'video-{t}.png')], check=True)
    write(out / 'sources.json', records)
    print(json.dumps(records, ensure_ascii=False))

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['prepare'])
    p.add_argument('song', choices=list(SOURCES))
    a = p.parse_args()
    prepare(a.song)
