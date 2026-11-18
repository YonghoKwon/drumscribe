"""Deterministic vector-outline glyph recovery, exclusively for textless PDFs.

No pixels, OCR, models, reference scores or filenames participate in recognition.
The OFL dictionary contains generic font glyphs only. Unknown paths are retained
with coordinates for review. Cubics are sampled by arc length so subdivision,
contour start point, winding and PDF fill-rule differences do not change labels.
"""
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import math
import numpy as np
from scipy.spatial import cKDTree, ConvexHull
from pdfminer.pdfdevice import PDFTextDevice
from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
from pdfminer.utils import apply_matrix_pt


def contours(path):
    result=[];points=[];current=None;start=None
    for op,*ps in path:
        if op=='m':
            if points:result.append(np.array(points))
            points=[ps[0]];current=start=np.array(ps[0],dtype=float)
        elif op=='l':
            current=np.array(ps[0]);points.append(current)
        elif op=='c' and current is not None:
            a=current;b,c,d=map(np.array,ps)
            for t in np.linspace(0,1,25)[1:]:points.append((1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d)
            current=d
        elif op=='h' and start is not None:
            points.append(start);current=start
    if points:result.append(np.array(points))
    return [a for a in result if len(a)>2]


def feature(path):
    parts=contours(path)
    if not parts:return None
    allpts=np.concatenate(parts);lo=allpts.min(axis=0);hi=allpts.max(axis=0);span=hi-lo
    if min(span)<1e-7:return None
    sampled=[]
    for part in parts:
        distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(part,axis=0),axis=1))]
        if distance[-1]<1e-8:continue
        t=np.linspace(0,distance[-1],max(16,64//len(parts)),endpoint=False)
        sampled.append(np.stack([np.interp(t,distance,part[:,i]) for i in (0,1)],axis=1))
    if not sampled:return None
    return dict(points=(np.concatenate(sampled)-lo)/max(span),lo=lo,span=span,parts=len(parts),ratio=span[0]/span[1])


@lru_cache(maxsize=1)
def dictionary():
    raw=json.loads((Path(__file__).parent/'data/outline-glyphs.json').read_text(encoding='utf-8'))
    out=[]
    for row in raw['glyphs']:
        path=[(op,*[(p[0],-p[1]) for p in ps]) for op,*ps in row['path']]
        f=feature(path)
        if f:out.append({**row,**f,'tree':cKDTree(f['points'])})
    return out


class Matcher:
    def __init__(self):self.cache={}
    def match(self,path,text_only=False):
        f=feature(path)
        if f is None:return None
        key=(text_only,f['parts'],round(f['ratio'],2),np.round(f['points'],2).tobytes())
        if key in self.cache:return self.cache[key],f
        ranks=[]
        for t in dictionary():
            if text_only and t['code']>=0xE000:continue
            if f['parts']!=t['parts']:continue
            aspect=abs(math.log(f['ratio']/t['ratio']))
            if aspect>.5:continue
            # Symmetric boundary distance with explicit aspect penalty.
            dist=t['tree'].query(f['points'])[0].mean()
            dist2=cKDTree(f['points']).query(t['points'])[0].mean()
            error=(dist+dist2)/2+aspect*.12
            ranks.append((error,t))
        ranks.sort(key=lambda x:x[0]);best=ranks[0] if ranks else None
        if best and best[0]>.075:best=None
        self.cache[key]=best
        return best,f


class Paths(PDFTextDevice):
    def __init__(self,manager,height):super().__init__(manager);self.height=height;self.shapes=[]
    def paint_path(self,state,stroke,fill,evenodd,path):
        def point(x,y):
            x,y=apply_matrix_pt(self.ctm,(x,y));return (x,self.height-y)
        p=[(op,*(point(coords[i],coords[i+1]) for i in range(0,len(coords),2))) for op,*coords in path]
        self.shapes.append(dict(path=p,fill=fill,stroke=stroke,evenodd=evenodd))


def split_path(path):
    """Separate disjoint outer contours, retaining enclosed hole contours."""
    parts=[]
    for item in path:
        if item[0]=='m':parts.append([])
        if parts:parts[-1].append(item)
    boxes=[]
    for part in parts:
        f=feature(part)
        boxes.append((f['lo'],f['lo']+f['span']) if f else None)
    groups=[]
    for i,b in enumerate(boxes):
        if b is None:continue
        owners=[j for j,c in enumerate(boxes) if j!=i and c is not None and np.all(c[0]<=b[0]+.001) and np.all(c[1]>=b[1]-.001) and np.prod(c[1]-c[0])>np.prod(b[1]-b[0])]
        owner=max(owners,key=lambda j:np.prod(boxes[j][1]-boxes[j][0])) if owners else i
        if owner not in [g[0] for g in groups]:groups.append((owner,[]))
        next(g[1] for g in groups if g[0]==owner).extend(parts[i])
    return [g[1] for g in groups]


def coalesce_nested(shapes,space):
    """Rejoin a glyph whose outer contour/holes were separate paint operations."""
    boxes={i:feature(s['path']) for i,s in enumerate(shapes) if s['fill']}
    ids=[i for i,f in boxes.items() if f is not None]
    bounds=np.array([np.r_[boxes[i]['lo'],boxes[i]['lo']+boxes[i]['span']] for i in ids])
    areas=np.array([np.prod(boxes[i]['span']) for i in ids])
    used=set();out=[]
    for i,s in enumerate(shapes):
        if i in used:continue
        f=boxes.get(i);group=[i]
        if f and f['parts']==1 and max(f['span'])<space*3:
            inside=(bounds[:,0]>=f['lo'][0]-.001)&(bounds[:,1]>=f['lo'][1]-.001)&(bounds[:,2]<=f['lo'][0]+f['span'][0]+.001)&(bounds[:,3]<=f['lo'][1]+f['span'][1]+.001)&(areas<np.prod(f['span'])*.95)
            group.extend(ids[k] for k in np.flatnonzero(inside) if ids[k]!=i and ids[k] not in used)
        used.update(group)
        out.append({**s,'path':[item for j in group for item in shapes[j]['path']]})
    return out


class OutlinePage:
    def __init__(self,source):self.source=source
    def __getattr__(self,key):return getattr(self.source,key)


def recover_page(page):
    """Return a page-compatible view; leave every text-bearing page untouched."""
    if page.chars or not (page.curves or page.rects):return page
    from .importer import _staffs, HEADS, RESTS
    result=OutlinePage(page);result.chars=[];result.outline_unknown=[]
    result.lines=list(page.lines);result.curves=[];result.rects=[]
    manager=PDFResourceManager();device=Paths(manager,page.height)
    PDFPageInterpreter(manager,device).process_page(page.page_obj)
    matcher=Matcher();staffs=_staffs(page)
    # Printer rounding produces alternating gaps (e.g. 4.56/4.68 pt). Recover
    # omitted systems without relaxing the existing text-PDF staff detector.
    linegroups=defaultdict(list)
    for l in page.lines:
        if l['width']>25 and l['height']<.15:linegroups[round(l['x0'],1),round(l['x1'],1)].append(l['top'])
    for (x0,x1),ys in linegroups.items():
        ys=sorted(set(round(y,3) for y in ys));i=0
        while i+4<len(ys):
            five=ys[i:i+5];gaps=np.diff(five);gap=float(np.mean(gaps))
            if 1<gap<12 and max(gaps)-min(gaps)<gap*.06:
                if not any(abs(s['top']-five[0])<.3 and abs(s['x0']-x0)<.3 for s in staffs):
                    staffs.append(dict(x0=x0,x1=x1,top=five[0],bottom=five[-1],space=gap))
                    result.lines=[l for l in result.lines if not (abs(l['x0']-x0)<.2 and abs(l['x1']-x1)<.2 and five[0]-.2<=l['top']<=five[-1]+.2 and l['height']<.15)]
                    for n in range(5):result.lines.append(dict(x0=x0,x1=x1,width=x1-x0,height=0,top=five[0]+n*gap,bottom=five[0]+n*gap))
                i+=5
            else:i+=1
    if not staffs:return result
    space=float(np.median([s['space'] for s in staffs]))
    # Printer output can contain a vocal/melody staff above the drum staff.
    # Select the actual percussion clef geometrically before measure splitting.
    full_system=any(s['x1']-s['x0']>page.width*.65 for s in staffs)
    result.outline_printer=full_system
    if full_system:
        # Keep exact beam rectangles, including short secondary hooks whose
        # silhouette alone can resemble a rectangular rest.
        result.rects=list(page.rects)
        from .outline_printer import percussion_staffs
        percussion=percussion_staffs(page,staffs)
        if percussion:
            rejected=[s for s in staffs if s not in percussion]
            # In a combined lead sheet, empty percussion staves can be hidden
            # for a system. A connector pairs visible melody+drum staves;
            # an unpaired system preserves elapsed silent drum measures.
            silent=[]
            for s in rejected:
                paired=any(abs(l['x0']-s['x0'])<.6 and l['width']<.3
                           and abs(l['top']-s['top'])<.6 and abs(l['bottom']-d['bottom'])<.6
                           for d in percussion if d['top']>s['top'] for l in page.lines)
                if not paired:silent.append(s)
            result.outline_silent=silent
            rejected=[s for s in rejected if s not in silent]
            result.lines=[l for l in result.lines if not any(l['width']>25 and l['height']<.15
                          and abs(l['x0']-s['x0'])<.2 and abs(l['x1']-s['x1'])<.2
                          and s['top']-.2<=l['top']<=s['bottom']+.2 for s in rejected)]
            result.other_staffs = rejected
            staffs=sorted([*percussion,*silent],key=lambda s:s['top'])
    # Microsoft prints full-system staff lines; expose measure segments to the
    # existing importer, using actual vertical bar geometry (never equal slices).
    for s in staffs:
        boundaries=sorted({round(l['x0'],3) for l in [*page.lines,*page.rects]
                           if l['width']<space*.4 and abs(l['top']-s['top'])<space*.25 and abs(l['bottom']-s['bottom'])<space*.25
                           and s['x0']+space*2<l['x0']<s['x1']-.4})
        if len(boundaries)>=2:
            result.lines=[l for l in result.lines if not (l['width']>25 and l['height']<.15 and abs(l['x0']-s['x0'])<.2 and abs(l['x1']-s['x1'])<.2 and s['top']-.2<=l['top']<=s['bottom']+.2)]
            for left,right in zip([s['x0'],*boundaries],[*boundaries,s['x1']]):
                if right-left<space*3:continue
                for n in range(5):result.lines.append(dict(x0=left,x1=right,width=right-left,height=0,top=s['top']+n*space,bottom=s['top']+n*space))

    def symbol(path):
        if full_system:
            from .outline_printer import is_beam
            f=feature(path)
            if f is not None and not any(p[0]=='c' for p in path):
                lo=f['lo'];span=f['span']
                ledgers=[l for l in page.lines if l['height']<.15 and abs(l['width']-span[0])<space*.5
                         and abs(l['x0']-lo[0])<space*.3
                         and min(abs(l['top']-lo[1]),abs(l['top']-lo[1]-span[1]))<space*.1]
                if is_beam(path,page.lines,space) and not ledgers:
                    result.curves.append(dict(x0=float(lo[0]),x1=float(lo[0]+span[0]),top=float(lo[1]),bottom=float(lo[1]+span[1]),
                                              width=float(span[0]),height=float(span[1]),path=path,pts=[p[-1] for p in path if len(p)>1],fill=True,stroke=False))
                    return True
        matched=matcher.match(path)
        if not matched:return False
        best,f=matched
        if full_system:
            from .outline_printer import geometric_glyph
            geometric=geometric_glyph(path,f,space)
            if geometric:best=geometric
        if best is None or (best[1]['code']<128 and best[0]>.04):
            # Legacy fonts also use a rounded, oblique diamond. Recognise its
            # area/convexity rather than distributing a GPL font outline.
            parts=contours(path)
            if len(parts)==1 and 1.1<f['ratio']<1.6:
                p=parts[0];area=abs(np.dot(p[:,0],np.roll(p[:,1],1))-np.dot(p[:,1],np.roll(p[:,0],1)))/2
                density=area/np.prod(f['span']);convexity=area/ConvexHull(p).volume
                if .50<density<.65 and .85<convexity<.97:
                    best=(.07,dict(code=0xE0DB,lo=-f['span']/2,span=f['span'],advance=f['span'][0],family='geometric-diamond'))
            if best is None:return False
        error,t=best;code=t['code'];lo=f['lo'];span=f['span']
        if full_system and t['family']=='BravuraText' and code>=0xE000:
            # BravuraText positions glyphs on a prose baseline. Geometry must
            # use the corresponding music-font origin, not that text offset.
            t=next((d for d in dictionary() if d['family']=='Bravura' and d['code']==code),t)
        size=max(span)/max(t['span']);x=lo[0]-t['lo'][0]*size;y=lo[1]-t['lo'][1]*size
        staff=min(staffs,key=lambda s:abs(y-(s['top']+s['bottom'])/2))
        if full_system and f['parts']==1 and .8<f['ratio']<1.2 and space*.25<span[1]<space*.5:
            if staff['top']-space*3<lo[1]<staff['bottom']+space*3:
                code=0xE1E7;x=lo[0];y=lo[1]+span[1]/2;size=space*4
        if full_system and y<staff['top']-space*.5:
            fat_lines=[l for l in page.lines if l['width']>space*5 and l['height']<.15
                       and l.get('linewidth',0)>space*.3
                       and abs(l['top']-(staff['top']+staff['bottom'])/2)<space*.3
                       and l['x0']<x<l['x1']]
            if fat_lines:
                alternative=matcher.match(path,text_only=True)
                if 0xE080<=code<=0xE089:
                    code=ord('0')+code-0xE080
                    t=dict(code=code,lo=[0,-1],span=[1,1],advance=span[0]/span[1],family='printer-geometric')
                    size=span[1];x=lo[0];y=lo[1]+span[1]
                elif alternative and alternative[0] and chr(alternative[0][1]['code']).isdigit():
                    error,t=alternative[0];code=t['code'];size=max(span)/max(t['span'])
                    x=lo[0]-t['lo'][0]*size;y=lo[1]-t['lo'][1]*size
        # Rounded rectangular whole/half rests can resemble an ordinary dash.
        # Their staff anchoring distinguishes them from short beams and text.
        near=min(staffs,key=lambda s:abs(lo[1]-s['top']-space))
        if 1.7<f['ratio']<3.2 and space*.4<span[1]<space*.8 and space<span[0]<space*2:
            whole=near['top']+space;half=near['top']+space*1.5
            if min(abs(lo[1]-whole),abs(lo[1]-half))<space*.15:
                code=0xE4E3 if abs(lo[1]-whole)<abs(lo[1]-half) else 0xE4E4
                x=lo[0];y=lo[1];size=space*4;staff=near
        if full_system and not any(p[0]=='c' for p in path) and 1.7<f['ratio']<3.2 and space*.4<span[1]<space*.8:
            ledgers=[l for l in page.lines if l['height']<.15 and abs(l['width']-span[0])<space*.5
                     and abs(l['x0']-lo[0])<space*.3
                     and min(abs(l['top']-lo[1]),abs(l['top']-lo[1]-span[1]))<space*.1]
            if ledgers:
                ledger=min(ledgers,key=lambda l:min(abs(l['top']-lo[1]),abs(l['top']-lo[1]-span[1])))
                code=0xE4E3 if abs(ledger['top']-lo[1])<abs(ledger['top']-lo[1]-span[1]) else 0xE4E4
                x=lo[0];y=lo[1];size=space*4
        if 0xE080<=code<=0xE089 and not (staff['x0']<=x<staff['x0']+space*8 and staff['top']-space*.2<lo[1]<staff['bottom'] and span[1]>space*1.3):
            alternative=matcher.match(path,text_only=True)
            if not alternative or alternative[0] is None:return False
            error,t=alternative[0];code=t['code'];size=max(span)/max(t['span']);x=lo[0]-t['lo'][0]*size;y=lo[1]-t['lo'][1]*size
        # Music glyphs must be close to a real staff; titles are never heads.
        if code>=0xE000:
            if not staff['top']-space*10<y<staff['bottom']+space*6:return False
            if code in HEADS|set(RESTS):
                y=staff['top']+round((y-staff['top'])/(space/2))*(space/2)
            if code in HEADS:
                if not (space*.35<span[0]<space*2.3 and space*.35<span[1]<space*2.3):return False
                # SMuFL heads use a baseline at their vertical centre.
                y=staff['top']+round(((lo[1]+span[1]/2)-staff['top'])/(space/2))*(space/2)
                # Hundredth-point origins remove sub-pixel printer noise;
                # staff-relative pitch and grace scale remain independent.
                x=round(float(lo[0]),2);size=space*(2.8 if span[1]<space*.85 else 4)
                stems=[l for l in (result.lines if full_system else page.lines) if l['width']<.3 and space*1.6<l['height']<space*12
                       and min(abs(l['x0']-x),abs(l['x0']-x-span[0]))<space*.5
                       and l['top']-space*.7<y<l['bottom']+space*.7]
                whole_cross=full_system and code==0xE0B3 and span[1]>space*1.3 and f['parts']>1
                if not stems and code not in (0xE0A2,0xE0A3) and not whole_cross:return False
                if not stems and error>(.04 if full_system else .025):return False
            rest_margin=4 if full_system else .5
            if code in RESTS and not staff['top']-space*rest_margin<y<staff['bottom']+space*rest_margin:return False
            if size>space*7:return False
        width=float(span[0]) if code>=0xE000 else float(t['advance']*size)
        if error>.04:
            result.outline_unknown.append(dict(shape=-1,rect=[float(lo[0]),float(lo[1]),float(lo[0]+span[0]),float(lo[1]+span[1])],suggested_code=hex(code),distance=float(error)))
        result.chars.append(dict(text=chr(code),x0=float(x),x1=float(x+width),top=float(lo[1]),bottom=float(lo[1]+span[1]),
                                 matrix=(1,0,0,1,float(x),float(page.height-y)),size=float(size),width=width,fontname='Outline-'+t['family']))
        result.chars[-1]['outline_ratio']=float(span[0]/span[1])
        result.chars[-1]['outline_descent']=t.get('descent',-.2)
        if code in HEADS and full_system and not stems and (code in (0xE0A2,0xE0A3) or whole_cross):result.chars[-1]['outline_whole']=True
        return True

    for index,shape in enumerate(coalesce_nested(device.shapes,space)):
        path=shape['path']
        if full_system and shape['fill']:
            from .outline_printer import separate_stem
            path,stem=separate_stem(path,space)
            if stem and not any(abs(l['x0']-stem['x0'])<.1 and abs(l['top']-stem['top'])<.2 and abs(l['bottom']-stem['bottom'])<.2 for l in result.lines):result.lines.append(stem)
        f=feature(path)
        if f is None:continue
        span=f['span'];lo=f['lo']
        curved=any(p[0]=='c' for p in path)
        # Staffs, stems, bars and beam polygons remain original geometry.
        structural=not curved and (min(span)<space*.25 or (span[0]>space*1.6 and span[1]<space*.85))
        if full_system and not curved and span[0]>space*.8 and space*.3<span[1]<space*.8:
            # A filled beam/hook terminates on a stem; a rest has a ledger.
            if any(l['width']<.3 and l['height']>space*1.6 and lo[0]-.5<l['x0']<lo[0]+span[0]+.5
                   and min(abs(l['top']-lo[1]-span[1]/2),abs(l['bottom']-lo[1]-span[1]/2))<space*3 for l in page.lines):structural=True
        consumed=False
        if shape['fill'] and not structural:
            consumed=symbol(path)
            if not consumed:
                pieces=split_path(path)
                if len(pieces)>1:
                    before=len(result.chars)
                    pending=len(result.outline_unknown)
                    consumed=all([symbol(piece) for piece in pieces])
                    if not consumed:
                        del result.chars[before:]
                        del result.outline_unknown[pending:]
            if not consumed:
                result.outline_unknown.append(dict(shape=index,rect=[float(lo[0]),float(lo[1]),float(lo[0]+span[0]),float(lo[1]+span[1])]))
        if consumed:continue
        # Filled curved glyphs must not masquerade as ties or beams.
        if shape['fill'] and curved:continue
        pts=[p[-1] for p in path if len(p)>1]
        item=dict(x0=float(lo[0]),x1=float(lo[0]+span[0]),top=float(lo[1]),bottom=float(lo[1]+span[1]),
                  width=float(span[0]),height=float(span[1]),path=path,pts=pts,fill=shape['fill'],stroke=shape['stroke'])
        result.curves.append(item)
    heads=[c for c in result.chars if ord(c['text']) in HEADS]
    for c in result.chars:
        code=ord(c['text']);y=page.height-c['matrix'][5]
        if code==0xE044:c['text']=chr(0xE1E7)
        if c['text'] in ('o','O','0','Q','q','+'):
            near=min(staffs,key=lambda s:abs(c['bottom']-s['top']))
            below=[h for h in heads if abs(h['x0']-c['x0'])<space and space*3<(page.height-h['matrix'][5])-c['bottom']<space*7]
            if c['bottom']>near['top']-space*2.5:below=[]
            height=c['bottom']-c['top'];ratio=c['outline_ratio']
            shape_ok=(.7<ratio<.9 and space*.9<height<space*1.1) if c['text']!='+' else (.85<ratio<1.15 and space*.9<height<space*1.3)
            adjacent=any(d is not c and d['text'].isascii() and d['text'].isalpha() and abs(page.height-d['matrix'][5]-y)<space*.5 and abs(d['x0']-c['x0'])<space*1.5 for d in result.chars)
            if adjacent:shape_ok=False
            if below and shape_ok:
                c['text']=chr(0xE5E5 if c['text']=='+' else 0xE5E7)
    # A pair of dots next to a drawn bar is a repeat; isolated dots augment.
    dots=[c for c in result.chars if ord(c['text'])==0xE1E7]
    for a in dots:
        ay=page.height-a['matrix'][5]
        pair=any(b is not a and abs(a['x0']-b['x0'])<space*.2 and abs(abs(ay-(page.height-b['matrix'][5]))-space)<space*.2 for b in dots)
        bar=any(l['width']<space*.3 and l['height']>=space*3.8 and abs(l['x0']-a['x0'])<space*1.5 and l['top']<ay<l['bottom'] for l in page.lines)
        if pair and bar:a['text']=chr(0xE044)
    # A printer may outline a complete metronome quarter as one path. Recover
    # its meaning from the explicit two-stroke equals and adjacent digits.
    if not any(ord(c['text'])==0xECA5 for c in result.chars):
        first=min(staffs,key=lambda s:s['top'])
        digits=[c for c in result.chars if c['text'].isdigit() and c['bottom']<first['top']-space*3]
        short=[r for r in page.rects if r['fill'] and space*.5<r['width']<space*2 and 0<r['height']<space*.15]
        for a in short:
            pair=any(b is not a and abs(a['x0']-b['x0'])<.1 and abs(a['width']-b['width'])<.1 and space*.15<abs(a['top']-b['top'])<space*.7 for b in short)
            nearby=sorted([c for c in digits if a['x1']<c['x0']<a['x1']+space*7 and abs(c['bottom']-a['top'])<space*1.5],key=lambda c:c['x0'])
            if pair and nearby:
                baseline=float(np.median([page.height-c['matrix'][5] for c in nearby]));x=float(a['x0'])
                for code,origin in ((ord('='),x),(0xECA5,x-space)):
                    result.chars.append(dict(text=chr(code),x0=origin,x1=origin+space,width=space,top=baseline-space,bottom=baseline,matrix=(1,0,0,1,origin,page.height-baseline),size=space*2,fontname='Outline-geometry'))
                break
    # Ordinary PDF text uses an em box, not the individual ink bounds. Restore
    # that box so upper/lowercase letters stay on the same text row downstream.
    for c in result.chars:
        if ord(c['text'])<128 and 'outline_descent' in c:
            y=page.height-c['matrix'][5];descent=c['outline_descent']
            c['top']=y-(1+descent)*c['size'];c['bottom']=y-descent*c['size']
    rows=[]
    ordinary=sorted([c for c in result.chars if ord(c['text'])<128],key=lambda c:page.height-c['matrix'][5])
    for c in ordinary:
        y=page.height-c['matrix'][5]
        if rows and abs(y-rows[-1][0])<space*.2:rows[-1][1].append(c)
        else:rows.append((y,[c]))
    for _,members in rows:
        top=float(np.median([c['top'] for c in members]));bottom=float(np.median([c['bottom'] for c in members]))
        for c in members:c['top']=top;c['bottom']=bottom
    # A small separator in H.H. is indistinguishable from an augmentation dot
    # without context. Restore the conventional label only with two adjacent H
    # letters and the geometric Open/Close word on their common baseline.
    letters=sorted([c for c in result.chars if c['text'].isascii() and c['text'].isalpha()],key=lambda c:c['x0'])
    additions=[];remove=set()
    for a in letters:
        if a['text']!='H':continue
        ay=page.height-a['matrix'][5]
        same=[c for c in letters if a['x0']<c['x0']<a['x0']+space*12 and abs(page.height-c['matrix'][5]-ay)<space*.25]
        if len(same)<5 or same[0]['text']!='H' or same[0]['x0']-a['x0']>space*2:continue
        word=''.join(c['text'] for c in same[1:]).lower()
        if not word.startswith(('open','close')):continue
        b=same[0];after=same[1]
        remove.update(id(c) for c in result.chars if c['text'] in ('.',',') and a['x0']<c['x0']<b['x0'] and abs(page.height-c['matrix'][5]-ay)<space*.5)
        for text,x in (('.',(a['x0']+b['x0'])/2),(' ',(b['x0']+after['x0'])/2)):
            additions.append(dict(text=text,x0=x,x1=x,width=0,top=min(a['top'],b['top'],after['top']),bottom=max(a['bottom'],b['bottom'],after['bottom']),matrix=(1,0,0,1,x,page.height-ay),size=a['size'],fontname='Outline-notation-label'))
    result.chars=[c for c in result.chars if id(c) not in remove]+additions
    return result


def review_unknown(page,bar):
    from .importer import RESTS

    for shape in getattr(page,'outline_unknown',[]):
        x0,y0,x1,y1=shape['rect'];left,top,right,bottom=bar['source_rect']
        if left<=x0<right and top<=y0<=bottom:
            # Unmatched lyric letters share a baseline outside the staff.
            # Leave isolated objects and anything near a rhythmic head in review.
            if getattr(page,'outline_printer',False):
                _,st,_,bt=bar['staff_rect']
                space=(bt-st)/4
                cy = (y0+y1)/2
                if bar.get('multi_measure_rest') and not (st-space <= cy <= bt+space):
                    # The count and both end caps independently identify this rest.
                    continue
                if any(s['x0'] <= x0 < s['x1'] and s['top']-space <= cy <= s['bottom']+space
                       for s in getattr(page, 'other_staffs', [])):
                    continue
                # A weak rest match has independent confirmation when it was
                # consumed at this column in a rhythmically complete voice.
                code = int(shape.get('suggested_code','0'),16)
                if code in RESTS and bar['duration_valid'] and any(
                        not row['heads'] and not row.get('implicit') and
                        abs(row['x']-x0)<space*.15 and
                        row.get('base_duration')==str(RESTS[code]) for row in bar['rhythm']):
                    continue
                if y0>bt+space and not any(abs(h['source_xy'][0]-x0)<space and abs(h['source_xy'][1]-y0)<2*space
                                             for h in bar['hits']):
                    peers={round(c['x0']/space) for c in page.chars if
                           len(c['text'])==1 and ord(c['text'])<128 and c['text'].isalnum()
                           and abs(c['bottom']-y1)<space*.65 and abs(c['x0']-x0)<space*8}
                    # Outlined Korean lyrics may have no Latin matches. Use
                    # adjacent syllable-sized boxes on the same baseline.
                    for peer in page.outline_unknown:
                        a,t,b,z = peer['rect']
                        if (space*.65 < b-a < space*2.6 and space*.8 < z-t < space*2.6
                                and abs(z-y1)<space*.35 and abs(a-x0)<space*8):
                            peers.add(round(a/space))
                    if len(peers)>=3:
                        continue
            bar['review'].append(dict(reason='읽지 못한 윤곽 도형을 확인해 주세요',**shape))
