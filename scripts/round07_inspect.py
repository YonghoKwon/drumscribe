import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.round07_probe import BASE, OUT
import pdfplumber

for pattern in ['*개화*Lv3.pdf', '*청록*Lv2.pdf', '*Shut_down_Lv2.pdf']:
    path = next(BASE.glob(pattern)); counts = Counter(); texts = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            counts.update(c['text'] for c in p.chars if 'MScore' in c['fontname'] or 'Bravura' in c['fontname'])
            texts.extend(c for c in p.extract_text().splitlines() if any(s in c.lower() for s in ['fine', 'coda', 'd.s', 'd.c', 'open', 'close']))
        p=pdf.pages[0]
        (OUT/(path.stem+'.json')).write_text(json.dumps(dict(chars=p.chars,lines=p.lines,rects=p.rects,curves=p.curves,height=p.height),ensure_ascii=False),encoding='utf-8')
    print(path.name, counts, texts)
    print('staff', [(round(x['x0'],2),round(x['x1'],2),round(x['top'],2)) for x in p.lines if x['width']>40 and x['height']<.1][:5])
    print('heads', [(c['text'],round(c['x0'],2),round(p.height-c['matrix'][5],2)) for c in p.chars if c['text'] in ['\ue0a4','\ue0a9','\ue0b3']][:16])
