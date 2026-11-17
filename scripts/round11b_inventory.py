"""Read actual printer geometry; private crops and contours stay under var/."""
from collections import Counter
import json
import numpy as np
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageDraw
from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
from backend.app.scores.outline import Paths, feature, Matcher, coalesce_nested
from scripts.round11_probe import BASE, write

OUT = __import__('pathlib').Path('var/qa/round11b')


def main():
    rows=[]
    for file_index,path in enumerate(sorted(BASE.glob('*너를*pdf')),1):
        groups={};matcher=Matcher();doc=pdfium.PdfDocument(path)
        with pdfplumber.open(path) as pdf:
            for pi,page in enumerate(pdf.pages):
                manager=PDFResourceManager();device=Paths(manager,page.height)
                PDFPageInterpreter(manager,device).process_page(page.page_obj)
                for shape in coalesce_nested(device.shapes,4.62):
                    f=feature(shape['path'])
                    if f is None or not shape['fill']:continue
                    # Shape clusters are local derived data, never repository assets.
                    key=(f['parts'],round(float(f['ratio']),2),np.round(f['points'],2).tobytes())
                    if key not in groups:
                        match=matcher.match(shape['path']);best=match[0] if match else None
                        groups[key]=dict(count=0,page=pi,rect=[*f['lo'],*(f['lo']+f['span'])],span=list(f['span']),parts=f['parts'],path=shape['path'],
                                         match=None if best is None else dict(code=hex(best[1]['code']),family=best[1]['family'],distance=best[0]))
                    groups[key]['count']+=1
            ordered=sorted(groups.values(),key=lambda r:-r['count'])
            write(OUT/f'file-{file_index}-shapes.json',ordered)
            tiles=[]
            for i,row in enumerate(ordered[:180]):
                x0,y0,x1,y1=row['rect'];page=doc[row['page']]
                # PDFium crop order left/bottom/right/top is easier via a full render.
                bitmap=page.render(scale=2).to_pil().convert('RGB')
                crop=bitmap.crop((int(max(0,x0-3)*2),int(max(0,y0-3)*2),int((x1+3)*2),int((y1+3)*2)))
                crop.thumbnail((150,110))
                tile=Image.new('RGB',(180,155),'#eeeeee');tile.paste(crop,((180-crop.width)//2,0))
                text=f"{i}: n={row['count']} {row['span'][0]:.1f}x{row['span'][1]:.1f}"
                if row['match']:text+='\n'+row['match']['code']+' '+row['match']['family']
                ImageDraw.Draw(tile).text((3,112),text,fill='black');tiles.append(tile)
            atlas=Image.new('RGB',(180*8,155*((len(tiles)+7)//8)),'white')
            for i,tile in enumerate(tiles):atlas.paste(tile,((i%8)*180,(i//8)*155))
            atlas.save(OUT/f'file-{file_index}-atlas.png')
            for pi in range(len(doc)):
                doc[pi].render(scale=1.5).to_pil().save(OUT/f'file-{file_index}-page-{pi+1}.png')
            rows.append(dict(file=path.name,clusters=len(ordered),counts=[dict(index=i,count=r['count'],span=r['span'],parts=r['parts'],match=r['match']) for i,r in enumerate(ordered[:100])]))
        doc.close()
    write(OUT/'inventory.json',rows)
    print(json.dumps([dict(file=r['file'],clusters=r['clusters']) for r in rows],ensure_ascii=False))


if __name__=='__main__':main()
