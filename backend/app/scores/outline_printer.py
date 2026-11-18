"""Geometry rules for full-system, textless printer output.

Only scalar features/rules live here. No paths copied from user scores, font
programs, filenames, reference annotations, or trained models are included.
"""
import numpy as np


def percussion_staffs(page, staffs):
    """A neutral percussion clef is two equal vertical rectangles on the staff."""
    selected=[]
    for staff in staffs:
        space=staff['space']
        marks=[r for r in page.rects if r.get('fill')
               and .4*space<r['width']<.65*space and 1.8*space<r['height']<2.2*space
               and staff['x0']<r['x0']<staff['x0']+space*4
               and abs(r['top']-staff['top']-space)<space*.2]
        if any(.6*space<abs(a['x0']-b['x0'])<space and abs(a['top']-b['top'])<.2
               for a in marks for b in marks if a is not b):selected.append(staff)
    return selected


def geometric_glyph(path, f, space):
    """Legacy angular X and rhythmic slash have a font-independent topology."""
    if f['parts']!=1 or any(p[0]=='c' for p in path):return None
    pts=np.array([p[1] for p in path if len(p)>1])
    if len(pts)<4:return None
    if np.linalg.norm(pts[0]-pts[-1])<.01:pts=pts[:-1]
    span=f['span'];ratio=f['ratio']
    area=abs(np.dot(pts[:,0],np.roll(pts[:,1],1))-np.dot(pts[:,1],np.roll(pts[:,0],1)))/2
    density=area/np.prod(span)
    code=None
    # Four narrow diagonal arms, with four concave corners around the centre.
    if len(pts)==12 and .8<ratio<1.1 and .9*space<span[1]<1.4*space and .15<density<.4:
        a=np.roll(pts,-1,axis=0)-pts;b=np.roll(pts,-2,axis=0)-np.roll(pts,-1,axis=0)
        turns=a[:,0]*b[:,1]-a[:,1]*b[:,0]
        if min(sum(turns>1e-4),sum(turns < -1e-4))==4:code=0xE0A9
    # Filled parallelogram used for a rhythmic slash, not a rest or a beam.
    if len(pts)==4 and .55<ratio<.8 and 1.5*space<span[1]<2*space and .25<density<.45:
        if abs(pts[0,0]-pts[3,0])<.01 and abs(pts[1,0]-pts[2,0])<.01:code=0xE0CF
    if code is None:return None
    return .03,dict(code=code,lo=-span/2,span=span,advance=float(span[0]),family='printer-geometric')


def is_beam(path, lines, space):
    """Measure quadrilateral thickness, independently of its slope/bbox height."""
    if any(p[0]=='c' for p in path):return False
    pts=[p[1] for p in path if len(p)>1]
    if len(pts)>1 and np.linalg.norm(np.array(pts[0])-pts[-1])<.01:pts=pts[:-1]
    if len(pts)!=4:return False
    pts=sorted(pts);left=pts[:2];right=pts[2:]
    if abs(left[0][0]-left[1][0])>.02 or abs(right[0][0]-right[1][0])>.02:return False
    width=right[0][0]-left[0][0]
    if width<space*.8:return False
    if not all(space*.3<abs(pair[0][1]-pair[1][1])<space*.8 for pair in (left,right)):return False
    ly=sum(p[1] for p in left)/2;ry=sum(p[1] for p in right)/2
    if abs(ry-ly)/width>.5:return False
    for l in lines:
        if l['width']>=.3 or l['height']<=space*1.6 or not left[0][0]-.5<l['x0']<right[0][0]+.5:continue
        cy=ly+(ry-ly)*(l['x0']-left[0][0])/width
        if min(abs(l['top']-cy),abs(l['bottom']-cy))<space*3:return True
    return False


def separate_stem(path, space):
    """Clip a straight protruding stem off a curved head in one filled path.

    The curved portion must occupy only one head-height. Curved flags or
    multiple heads outside that band remain unresolved instead of being cut.
    """
    from .outline import contours
    curves=[p for op,*ps in path if op=='c' for p in ps]
    if not curves:return path,None
    points=np.array(curves);low=points.min(axis=0);high=points.max(axis=0)
    if not .35*space<high[1]-low[1]<1.4*space:return path,None
    long=[];previous=None
    for op,*ps in path:
        if op=='l' and previous is not None and abs(ps[0][0]-previous[0])<space*.03 and abs(ps[0][1]-previous[1])>space*1.6:
            long.append((previous,ps[0]))
        if ps:previous=ps[-1]
    if not long:return path,None
    xs=[p[0] for pair in long for p in pair]
    if max(xs)-min(xs)>space*.25:return path,None
    ys=[p[1] for pair in long for p in pair]
    if min(ys)>=low[1]-space*1.6 and max(ys)<=high[1]+space*1.6:return path,None
    clipped=[]
    for contour in contours(path):
        poly=list(contour)
        for bound,sign in ((low[1],1),(high[1],-1)):
            out=[]
            for a,b in zip(poly,poly[1:]+poly[:1]):
                ai=(a[1]-bound)*sign>=0;bi=(b[1]-bound)*sign>=0
                if ai:out.append(a)
                if ai!=bi:
                    t=(bound-a[1])/(b[1]-a[1]);out.append(a+t*(b-a))
            poly=out
            if not poly:break
        if len(poly)>2:clipped.extend([('m',tuple(poly[0])),*[('l',tuple(p)) for p in poly[1:]],('h',)])
    if not clipped:return path,None
    x=float(np.mean(xs));center=float((low[1]+high[1])/2)
    top=min(min(ys),center);bottom=max(max(ys),center)
    return clipped,dict(x0=x,x1=x,top=top,bottom=bottom,width=0,height=bottom-top)


def multirest(page, staff):
    """Count above an H-shaped rest, supported by its two vertical end caps."""
    if hasattr(page,'multi_rest_count'):
        count=page.multi_rest_count(staff)
        if count or page.printed_layout:return count
    s=staff['space'];middle=(staff['top']+staff['bottom'])/2
    beams=[r for r in [*page.rects,*page.curves,*page.lines] if (r.get('fill') or r.get('linewidth',0)>s*.3) and r['width']>s*5
           and r['height']<s*.8 and abs((r['top']+r['bottom'])/2-middle)<s*.25
           and staff['x0']<r['x0']<r['x1']<staff['x1']]
    for beam in beams:
        caps=[l for l in page.lines if l['width']<.3 and s*.7<l['height']<s*2.2
              and abs((l['top']+l['bottom'])/2-middle)<s*.3
              and min(abs(l['x0']-beam['x0']),abs(l['x0']-beam['x1']))<s*.2]
        if len(caps)<2:continue
        digits=sorted([c for c in page.chars if c['text'].isdigit()
                       and beam['x0']<c['x0']<beam['x1']
                       and staff['top']-s*5<page.height-c['matrix'][5]<staff['top']],key=lambda c:c['x0'])
        if digits:
            count=int(''.join(c['text'] for c in digits))
            if 1<count<=128:return count
    return None


def read_bar(page, staff, symbols, hat_position, signature):
    """Count independent stem-direction voices without summing concurrent time."""
    from .importer import _read_bar, _stems, _head_duration, HEADS, RESTS
    from fractions import Fraction as F
    s=staff['space'];stems=_stems(page,staff)
    silent=any(abs(staff['top']-r['top'])<.3 for r in getattr(page,'outline_silent',[]))
    count=multirest(page,staff)
    if count and getattr(page,'scan_geometry',False):
        attacks = [h for h in symbols if h['code'] in HEADS and h.get('scan_detector') == 'masked-template'
                   and staff['x0'] < h['x'] < staff['x1'] and staff['top']-s <= h['y'] <= staff['bottom']+s]
        if attacks and max(h['x'] for h in attacks)-min(h['x'] for h in attacks) > 4*s:
            # A beam above several independent attack columns is not an H-rest.
            count = None
    if silent or count:
        controls = [g for g in symbols if 0xE080 <= g['code'] <= 0xE089] if getattr(page,'scan_geometry',False) else []
        bar=_read_bar(page,staff,controls,hat_position,signature)
        n,d=map(int,bar['time_signature'].split('/'));duration=F(n*4,d)
        bar.update(duration_quarters=str(duration),duration_valid=True,
                   rhythm=[dict(x=(staff['x0']+staff['x1'])/2,position='0',duration=str(duration),beams=0,heads=0,voice=1)],review=[])
        if count:bar['multi_measure_rest']=count
        if silent:
            bar['hidden_percussion_staff']=True
            if any(g['code'] in HEADS and staff['x0'] <= g['x'] < staff['x1']
                   and staff['top'] <= g['y'] <= staff['bottom'] for g in symbols):
                bar['review'].append(dict(reason='드럼 오선이 생략된 구간의 쉼표를 확인해 주세요'))
        return bar
    local=[h for h in symbols if staff['x0']-.1<=h['x']<staff['x1']-.1
           and staff['top']-s*3<=h['y']<=staff['bottom']+s*3]
    partitions={0:[],1:[]}
    controls=[h for h in symbols if h['code'] not in HEADS|set(RESTS)]
    for h in local:
        if h['code'] in HEADS:
            _,_,stem=_head_duration(page,[h],symbols,stems,s)
            voice=int(stem is not None and abs(stem['top']-h['y'])<abs(stem['bottom']-h['y']))
            if not stem and h.get('outline_whole') and h['y']>staff['top']+3*s:
                if any(g.get('outline_whole') and abs(g['x']-h['x'])<s and g['y']<h['y']-2*s for g in local):
                    voice=1
            if stem is not None and getattr(page,'scan_geometry',False):
                # A cymbal head can lie halfway along a shared up stem. Its
                # left/right attachment is less ambiguous than endpoint range.
                voice=int(abs(stem['x0']-h['x'])<abs(stem['x0']-h['x']-h['width']))
            partitions[voice].append(h)
        elif h['code'] in RESTS:
            voice=int(h['y']>staff['top']+s*3)
            partitions[voice].append(h)
    voices=[]
    for voice,notes in partitions.items():
        if notes:
            voice_controls = controls
            if getattr(page,'scan_geometry',False):
                owners = {(n['x'],n['y']) for n in notes}
                voice_controls = [c for c in controls if not c.get('hat_owner') or tuple(c['hat_owner']) in owners]
            bar=_read_bar(page,staff,[*voice_controls,*notes],hat_position,signature)
            if getattr(page,'scan_geometry',False) and not bar['duration_valid']:
                from .scan_printed import grace_candidate
                candidate = grace_candidate(notes,stems,s)
                if candidate:
                    retry = _read_bar(page,staff,[*voice_controls,*candidate],hat_position,signature)
                    if retry['duration_valid']:
                        bar = retry
                        bar['review'].append(dict(source='scan-voice',reason='짧은 기둥의 꾸밈음 연결을 확인해 주세요'))
            for hit in [*bar['hits'],*bar.get('tie_continuations',[])]:hit['voice']=voice+1
            for rhythm in bar['rhythm']:rhythm['voice']=voice+1
            voices.append((voice+1,bar))
    if not voices:
        return _read_bar(page,staff,symbols,hat_position,signature)
    if getattr(page,'printed_layout',False):
        from .scan_printed import align_voices
        align_voices(staff,voices)
    base=voices[0][1]
    base['voice_durations']={str(v):b['duration_quarters'] for v,b in voices}
    base['duration_valid']=all(b['duration_valid'] for _,b in voices)
    base['duration_quarters']=str(max(F(b['duration_quarters']) for _,b in voices))
    # Retain every voice's evidence, including incomplete/overlong voices.
    base['hits']=sorted([h for _,b in voices for h in b['hits']],key=lambda h:(h['tick'],h['voice'],h['source_xy'][0]))
    base['rhythm']=sorted([h for _,b in voices for h in b['rhythm']],key=lambda h:(F(h['position']),h['voice']))
    review=[]
    for voice,b in voices:
        for r in b['review']:
            item={**r,'voice':voice} if r['reason']=='음길이 합이 박자표와 달라요' else r
            if item not in review:review.append(item)
    base['review']=review
    base['symbols']=[h for h in symbols if staff['x0']-.1<=h['x']<staff['x1']-.1
                     and staff['top']-s*10<h['y']<staff['bottom']+s*6]
    if getattr(page,'scan_geometry',False):
        owners = {(h['x'],h['y']) for h in local if h['code'] in HEADS}
        base['symbols'] = [h for h in base['symbols'] if
                           abs(h.get('scan_staff_top',staff['top'])-staff['top'])<s*.4
                           and (h['code'] not in HEADS or (h['x'],h['y']) in owners)
                           and ('hat_owner' not in h or tuple(h['hat_owner']) in owners)]
    continuations=[h for _,b in voices for h in b.get('tie_continuations',[])]
    if continuations:base['tie_continuations']=continuations
    implicit=[r for _,b in voices for r in b.get('implicit_voice_rests',[])]
    if implicit:base['implicit_voice_rests']=implicit
    return base
