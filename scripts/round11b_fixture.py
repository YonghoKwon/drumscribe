"""Self-authored full-system OFL score with two concurrent rhythmic voices."""
import json
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import NameObject,DecodedStreamObject,DictionaryObject
from scripts.round11_convert import commands,transform


def printer_score(path,collapsed=False,legends=False):
    data=json.loads(Path('backend/app/scores/data/outline-glyphs.json').read_text(encoding='utf-8'))['glyphs']
    glyphs={r['code']:r for r in data if r['family']=='Bravura'}
    letters={r['code']:r for r in data if r['family']=='Edwin'}
    ops=['.6 w']
    def glyph(code,x,y,size=20):
        ops.extend([commands(transform(glyphs[code]['path'],(size,0,0,size,x,y)),0),'f'])
    for n in range(5):ops.append(f'30 {200-n*5} m 570 {200-n*5} l S')
    for right in (165,300,435,570):ops.append(f'{right} 200 m {right} 180 l S')
    ops.extend(['35 185 2.5 10 re f','38.75 185 2.5 10 re f'])
    for bar in range(4):
        left=30+135*bar
        if legends and bar in (0,2):
            x=left+25
            for c in ('Ride' if bar==0 else 'Closed H.H'):
                if c==' ':x+=2;continue
                row=letters[ord(c)];ops.extend([commands(transform(row['path'],(7,0,0,7,x,240)),0),'f']);x+=row['advance']*7
        if collapsed and bar==0:
            ops.extend(['3.2 w','70 190 m 140 190 l S','.6 w','70 185 m 70 195 l S','140 185 m 140 195 l S'])
            glyph(0xE083,100,211)
            continue
        for beat in range(8):
            x=left+25+beat*13
            glyph(0xE0A9,x,202.5)
            ops.append(f'{x+4.8} 202.5 m {x+4.8} 220 l S')
        ops.extend([f'{left+29.8} 220 m {left+120.8} 220 l {left+120.8} 222.5 l {left+29.8} 222.5 l h f'])
        for beat in range(4):
            x=left+25+beat*26;glyph(0xE0A4,x,182.5)
            ops.append(f'{x} 182.5 m {x} 165 l S')
    writer=PdfWriter();page=writer.add_blank_page(width=600,height=300)
    stream=DecodedStreamObject();stream.set_data('\n'.join(ops).encode('ascii'))
    page[NameObject('/Contents')]=writer._add_object(stream);page[NameObject('/Resources')]=DictionaryObject()
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('wb') as f:writer.write(f)
    return path
