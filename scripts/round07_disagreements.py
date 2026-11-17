"""At most four development bars for separate visual adjudication, var only."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.round07_pdf_eval import BASE,PATTERNS,OUT,SOURCE,write
from PIL import Image,ImageDraw
import pypdfium2

cases=[('shutdown',1,3),('shutdown',2,3),('cheongrok',1,87),('gaehwa',3,49)]
panels=[];rows=[]
for song,level,number in cases:
    score=json.loads((OUT/song/f'lv{level}/import.json').read_text(encoding='utf-8'))
    bar=score['bars'][number-1];ref=json.loads((SOURCE/song/f'lv{level}.reference.json').read_text(encoding='utf-8'))
    expected=next(b for b in ref['bars'] if b['number']==number)
    path=next(BASE.glob(PATTERNS[song].format(level=level)))
    with pypdfium2.PdfDocument(path) as pdf:
        page=pdf[bar['page']-1];bitmap=page.render(scale=4);image=bitmap.to_pil().copy();bitmap.close();page.close()
    rect=bar['source_rect'];crop=image.crop(tuple(round(x*4) for x in rect));panel=Image.new('RGB',(max(1000,crop.width),crop.height+35),'white');panel.paste(crop,(0,35));ImageDraw.Draw(panel).text((10,8),f'{song} Lv{level} bar {number}',fill='black');panels.append(panel)
    rows.append(dict(song=song,level=level,measure=number,imported=bar['hits'],reference=expected['hits']))
dest=OUT/'adjudication';dest.mkdir(exist_ok=True)
canvas=Image.new('RGB',(max(p.width for p in panels),sum(p.height for p in panels)),'white');y=0
for panel in panels:canvas.paste(panel,(0,y));y+=panel.height
canvas.save(dest/'four-bars.png');write(dest/'four-bars.json',rows)
