"""Inspect font-shape compatibility locally; no song content is written."""
from io import BytesIO
from fontTools.ttLib import TTFont
from pdfminer.pdfdevice import PDFTextDevice
from pdfminer.pdfpage import PDFPage
from pdfminer.pdfinterp import PDFResourceManager,PDFPageInterpreter
from scripts.round11_convert import glyph_path,transform
from scripts.round11_probe import BASE,OUT
from backend.app.scores.outline import Matcher,feature,dictionary

class Inspect(PDFTextDevice):
    def __init__(self,r):super().__init__(r);self.seen=set();self.m=Matcher();self.fonts={};self.drawings=[]
    def render_char(self,matrix,font,size,scaling,rise,cid,ncs,state):
        text=font.to_unichr(cid)
        if len(text)==1 and 0xE000<=ord(text)<=0xF8FF and ord(text) not in self.seen:
            self.seen.add(ord(text));key=font.fontname
            if key not in self.fonts:self.fonts[key]=TTFont(BytesIO(font.fontfile.get_data()))
            tt=self.fonts[key];path=transform(glyph_path(tt,tt.getGlyphOrder()[cid]),(1,0,0,-1,0,0));f=feature(path);r=self.m.match(path)
            self.drawings.append((ord(text),path,f))
            print(hex(ord(text)),f['parts'],round(f['ratio'],3),None if r[0] is None else (hex(r[0][1]['code']),round(float(r[0][0]),5)), 'target',[(t['parts'],round(t['ratio'],3)) for t in dictionary() if t['code']==ord(text)],flush=True)
        return font.char_width(cid)*size*scaling

if __name__=='__main__':
    r=PDFResourceManager();d=Inspect(r);i=PDFPageInterpreter(r,d)
    with next(BASE.glob('*Shut_down_Lv2.pdf')).open('rb') as f:
        for p in PDFPage.get_pages(f):i.process_page(p)
    from pypdf import PdfWriter
    from pypdf.generic import NameObject,DecodedStreamObject,DictionaryObject
    from scripts.round11_convert import commands
    import pypdfium2
    w=PdfWriter();p=w.add_blank_page(width=600,height=300);ops=[]
    for n,(code,path,f) in enumerate(d.drawings):
        scale=40/max(f['span']);x=20+(n%8)*72;y=240-(n//8)*100
        ops.append(commands(transform(path,(scale,0,0,-scale,x-f['lo'][0]*scale,y+f['lo'][1]*scale)))+' f')
    st=DecodedStreamObject();st.set_data('\n'.join(ops).encode());p[NameObject('/Contents')]=w._add_object(st);p[NameObject('/Resources')]=DictionaryObject()
    target=OUT/'font-shapes.pdf'
    with target.open('wb') as out:w.write(out)
    with pypdfium2.PdfDocument(target) as pdf:pdf[0].render(scale=2).to_pil().save(OUT/'font-shapes.png')
    print('order',[hex(c) for c,_,_ in d.drawings])
