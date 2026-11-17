"""Read-only PDF inventory for ROUND-11; no user material leaves var/."""
from pathlib import Path
import json
import pdfplumber
from pypdf import PdfReader

BASE = Path('C:/Users/ho270/OneDrive/바탕 화면/드럼 악보/악보_열드럼')
OUT = Path('var/qa/round11')
SOURCE = Path('C:/Project/drumscribe/var/real')
PATTERNS = {'shutdown': '*Shut_down_Lv{level}.pdf', 'cheongrok': '*청록_Lv{level}.pdf',
            'gaehwa': '*개화_Lv{level}.pdf', 'pichailban': '*피차일반 Lv{level}.pdf',
            'hama': '*하마_Lv{level}.pdf', 'oort': '*오르트_구름_Lv{level}.pdf'}

def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__':
    for path in list(BASE.glob('*Shut_down_Lv1.pdf')) + list(BASE.glob('*너를*pdf')):
        r = PdfReader(path)
        print(path.name, len(r.pages), r.metadata)
        with pdfplumber.open(path) as pdf:
            a = pdf.pages[0]
            print('objects', {k:len(v) for k,v in a.objects.items()})
            print('fonts', sorted(set(c['fontname'] for c in a.chars)))
            print('curves', [(c['fill'],c['stroke'],c['width'],c['height'],c.get('path',[])[:5]) for c in a.curves[:3]])
        print('resources', r.pages[0]['/Resources'].keys())
