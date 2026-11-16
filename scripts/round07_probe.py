"""Read-only development PDF structure probe. No confirmation inputs."""
import json
from pathlib import Path
import sys
from collections import Counter
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
import pdfplumber
import pypdfium2

BASE = Path('C:/Users/ho270/OneDrive/바탕 화면/드럼 악보/악보_열드럼')
OUT = runtime.VAR/'qa/round07/probe'


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path = next(BASE.glob('*Shut_down_Lv1.pdf'))
    with pdfplumber.open(path) as pdf:
        print('metadata', pdf.metadata, 'pages', len(pdf.pages))
        page = pdf.pages[0]
        print('fonts', Counter(c['fontname'] for c in page.chars))
        print('music', Counter((c['fontname'], c['text']) for c in page.chars if 'MScore' in c['fontname'] or 'Bravura' in c['fontname']))
        print('counts',len(page.chars),len(page.lines),len(page.curves),len(page.rects))
        data = dict(chars=page.chars, lines=page.lines, curves=page.curves, rects=page.rects)
        (OUT/'page1.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        print('text',page.extract_text()[:3000])
        print('lines',page.lines[:12])
        print('chars',page.chars[:6])
    with pypdfium2.PdfDocument(path) as pdf:
        page = pdf[0]
        bitmap = page.render(scale=1.5)
        bitmap.to_pil().save(OUT/'page1.png')
        bitmap.close(); page.close()


if __name__ == '__main__':
    main()
