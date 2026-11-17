"""Self-authored tiny outline score, drawn exclusively with OFL dictionary paths."""
import json
from pathlib import Path
from pypdf import PdfWriter
from pypdf.generic import NameObject,DecodedStreamObject,DictionaryObject
from scripts.round11_convert import commands,transform,split_curves

def outline_pdf(path,printer=False,unknown=False,hat_labels=False):
    data=json.loads(Path('backend/app/scores/data/outline-glyphs.json').read_text(encoding='utf-8'))['glyphs']
    glyphs={r['code']:r for r in data if r['family']=='Bravura'}
    text={r['code']:r for r in data if r['family']=='Edwin'}
    writer=PdfWriter();page=writer.add_blank_page(width=600,height=300);ops=['.6 w']
    def glyph(code,x,y,size=20):
        row=(glyphs if code>=0xE000 else text)[code]
        p=transform(row['path'],(size,0,0,size,x,y))
        if printer:p=split_curves(p)
        ops.append(commands(p,.0075 if printer else 0))
        ops.append('f*' if printer else 'f')
        return row['advance']*size
    glyph(0xECA5,40,247,12)
    x=50
    for c in '= 120':x+=glyph(ord(c),x,247,12) if c!=' ' else 3
    for bar in range(4):
        left=30+bar*135;right=left+135
        for n in range(5):ops.append(f'{left} {200-n*5} m {right} {200-n*5} l S')
        ops.append(f'{right} 200 m {right} 180 l S')
        if bar==0:glyph(0xE084,left+2,195);glyph(0xE084,left+2,185)
        if hat_labels and bar in (0,2):
            label='H,H Open' if bar==0 else 'H,H Close';tx=left+15
            for c in label:tx+=glyph(ord(c),tx,231,7) if c!=' ' else 2
        for beat in range(4):
            x=left+25+beat*25
            y=202.5 if hat_labels else 182.5 if beat%2==0 else 192.5
            glyph(0xE0A9 if hat_labels else 0xE0A4,x,y)
            ops.append(f'{x+5.9} {y} m {x+5.9} 219 l S')
    if unknown:ops.append('90 188 m 91 180 l 92 188 l 93 180 l 94 188 l 95 180 l 96 188 l 97 180 l 98 188 l 99 180 l 100 188 l 101 180 l 102 188 l 103 180 l 104 188 l h f')
    stream=DecodedStreamObject();stream.set_data('\n'.join(ops).encode('ascii'))
    page[NameObject('/Contents')]=writer._add_object(stream);page[NameObject('/Resources')]=DictionaryObject()
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('wb') as f:writer.write(f)
    return path

if __name__=='__main__':outline_pdf('var/qa/round11/self-authored.pdf',printer=True,unknown=True)
