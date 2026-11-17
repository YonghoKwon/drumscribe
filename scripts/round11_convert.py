"""Replace embedded text draws with their glyph paths, preserving PDF geometry.

Private derivatives ONLY in var/. Uses no OCR, raster tracing or external renderer.
GPL-with-font-exception embedded fonts remain in private derivatives, never assets.
"""
from io import BytesIO
from pathlib import Path
import math
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
from pdfminer.converter import PDFLayoutAnalyzer
from pdfminer.pdfinterp import PDFResourceManager, PDFPageInterpreter
from pdfminer.pdfpage import PDFPage
from pdfminer.utils import apply_matrix_pt
from pypdf import PdfWriter
from pypdf.generic import NameObject, DecodedStreamObject, DictionaryObject


class PathPen(BasePen):
    def __init__(self, glyphset):
        super().__init__(glyphset); self.path=[]
    def _moveTo(self,p): self.path.append(('m',p))
    def _lineTo(self,p): self.path.append(('l',p))
    def _curveToOne(self,a,b,c): self.path.append(('c',a,b,c))
    def _closePath(self): self.path.append(('h',))
    def _endPath(self): pass


def glyph_path(font, name):
    gs=font.getGlyphSet(); pen=PathPen(gs); gs[name].draw(pen)
    return pen.path


def transform(path, matrix):
    return [(op, *(apply_matrix_pt(matrix,p) for p in points)) for op,*points in path]


def commands(path, quantum=0):
    def number(n):
        if quantum: n=round(n/quantum)*quantum
        return f'{n:.6f}'.rstrip('0').rstrip('.') or '0'
    return '\n'.join(' '.join([*(number(v) for p in points for v in p),op]) for op,*points in path)


def split_curves(path):
    """Subdivide every cubic exactly at t=.5, modelling printer segmentation."""
    out=[]; current=None
    for item in path:
        op,*pts=item
        if op=='c':
            a,b,c,d=current,*pts
            mid=lambda p,q:tuple((x+y)/2 for x,y in zip(p,q))
            ab=mid(a,b);bc=mid(b,c);cd=mid(c,d);abc=mid(ab,bc);bcd=mid(bc,cd);m=mid(abc,bcd)
            out.extend([('c',ab,abc,m),('c',bcd,cd,d)])
        else:out.append(item)
        if pts:current=pts[-1]
    return out


class Outliner(PDFLayoutAnalyzer):
    def __init__(self, manager, writer, printer=False):
        super().__init__(manager);self.writer=writer;self.fonts={};self.printer=printer
    def begin_page(self,page,ctm):
        super().begin_page(page,ctm);self.ops=[]
        self.target=self.writer.add_blank_page(width=self.cur_item.width,height=self.cur_item.height)
    def paint_path(self,state,stroke,fill,evenodd,path):
        # Images/decoration are intentionally excluded; all vector geometry kept.
        path=[(op,*(tuple(coords[i:i+2]) for i in range(0,len(coords),2))) for op,*coords in path]
        scale=math.hypot(self.ctm[0],self.ctm[1])
        self.ops.extend(['q',f'{state.linewidth*scale:.6f} w',commands(transform(path,self.ctm)),
                         ('B*' if evenodd else 'B') if fill and stroke else ('f*' if evenodd else 'f') if fill else 'S' if stroke else 'n','Q'])
    def render_char(self,matrix,font,fontsize,scaling,rise,cid,ncs,state):
        key=font.fontname
        if key not in self.fonts:
            if not hasattr(font,'fontfile'):raise ValueError(f'Embedded TrueType font required: {key}')
            self.fonts[key]=TTFont(BytesIO(font.fontfile.get_data()))
        tt=self.fonts[key];upem=tt['head'].unitsPerEm
        # Qt exports Identity-H CIDToGIDMap Identity; reject anything else rather
        # than silently substituting a Unicode lookalike or a missing glyph.
        name=tt.getGlyphOrder()[cid]
        path=glyph_path(tt,name)
        local=(fontsize*scaling/upem,0,0,fontsize/upem,0,rise)
        path=transform(transform(path,local),matrix)
        if self.printer:path=split_curves(path)
        if path:self.ops.extend([commands(path,.0075 if self.printer else 0),'f*' if self.printer else 'f'])
        return font.char_width(cid)*fontsize*scaling
    def end_page(self,page):
        s=DecodedStreamObject();s.set_data('\n'.join(self.ops).encode('ascii'))
        self.target[NameObject('/Contents')]=self.writer._add_object(s)
        self.target[NameObject('/Resources')]=DictionaryObject()


def convert(source,target,printer=True):
    target=Path(target)
    if not target.resolve().is_relative_to(Path('var').resolve()):raise ValueError('Private output must stay under var/')
    writer=PdfWriter();manager=PDFResourceManager();device=Outliner(manager,writer,printer)
    interpreter=PDFPageInterpreter(manager,device)
    with open(source,'rb') as f:
        for page in PDFPage.get_pages(f):interpreter.process_page(page)
    target.parent.mkdir(parents=True,exist_ok=True)
    writer.add_metadata({'/Creator':'drumscribe private outline conversion; split cubics, 0.0075pt quantisation' if printer else 'drumscribe private outline conversion'})
    with target.open('wb') as f:writer.write(f)
    return target
