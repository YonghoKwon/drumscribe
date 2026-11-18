"""Associate printed articulations with their rhythmic column and voice."""
GLYPHS = {0xE4A0: '>', 0xE4A1: '>', 0xE4AC: '^', 0xE4AD: '^',
          0xE4A2: 'staccato', 0xE4A3: 'staccato'}


def path_mark(curve, space):
    width, height = curve['width']/space, curve['height']/space
    points = curve['pts']
    ops = [cmd[0] for cmd in curve.get('path', [])]
    if ops == ['m', 'l', 'l'] and len(points) == 3:
        (x0,y0),(x1,y1),(x2,y2) = points
        if .65 < width < 1.9 and .35 < height < 1.2:
            if abs(x0-x2)<.12*space and x1>max(x0,x2) and min(y0,y2)<y1<max(y0,y2):
                return '>'
        if .45 < width < 1.5 and .65 < height < 2:
            if abs(y0-y2)<.12*space and y1<min(y0,y2) and min(x0,x2)<x1<max(x0,x2):
                return '^'
    if (curve.get('fill') and .22<width<.5 and .22<height<.5
            and abs(width-height)<.06 and ops.count('c')==4):
        return 'staccato'


def assign_articulations(page, staff, bar):
    notes = [*bar['hits'], *bar.get('tie_continuations', [])]
    space = staff['space']
    glyphs = [(g['x']+g['width']/2,g['y'],GLYPHS[g['code']])
              for g in bar['symbols'] if g['code'] in GLYPHS
              and staff['top']-8*space<g['y']<staff['bottom']+3*space]
    marks = list(glyphs)
    for c in page.curves:
        if not (staff['x0'] <= c['x0'] < staff['x1'] and
                staff['top']-8*space < c['top'] < staff['bottom']+4*space):
            continue
        label = path_mark(c,space)
        if label:
            marks.append(((c['x0']+c['x1'])/2,(c['top']+c['bottom'])/2,label))
    if any(label=='>' for _,_,label in marks):
        for h in notes:
            h.pop('accent',None)
    for x,y,label in marks:
        candidates = [h for h in notes if abs(h['source_xy'][0]+.55*space-x)<space
                      and abs(h['source_xy'][1]-y)<8*space]
        if not candidates:
            bar['review'].append(dict(reason='연결할 음표가 없는 아티큘레이션', xy=[x,y]))
            continue
        def distance(hit):
            hx, hy = hit['source_xy']
            return ((hx+.55*space-x)**2 + (hy-y)**2)**.5
        candidates.sort(key=distance)
        owner = candidates[0]
        if len(candidates)>1 and distance(candidates[1])-distance(owner)<.2*space:
            bar['review'].append(dict(reason='표지에 가까운 머리가 여럿이에요', xy=[x,y]))
        for h in candidates:
            if (h.get('voice'),h.get('group_x')) != (owner.get('voice'),owner.get('group_x')):
                continue
            if h is not owner and getattr(page,'musescore4',False):
                continue
            if label=='>' and owner.get('source_head')=='0xe0b3' and h is not owner and y<owner['source_xy'][1]:
                h['shared_accent']=True
            if (label=='>' and owner['source_head']=='0xe0a4' and h is not owner
                    and y<owner['source_xy'][1]<h['source_xy'][1]):
                h['shared_drum_accent']=True
            if label=='>':
                h['accent']=True
            elif label not in h.setdefault('articulations',[]):
                h['articulations'].append(label)

def hat_paths(page, staff, symbols):
    """Find an open circle or two crossing strokes directly over a cymbal."""
    sp = staff['space']
    top = staff['top']
    def above(obj):
        return (staff['x0']<=obj['x0']<staff['x1'] and
                top-8*sp<obj['top']<obj['bottom']<top-.6*sp)
    marks = []
    for curve in page.curves:
        if not above(curve) or curve.get('fill') or not curve.get('stroke'):
            continue
        ops=[op[0] for op in curve.get('path',[])]
        if (.45*sp<curve['width']<1.25*sp and abs(curve['width']-curve['height'])<.14*sp
                and ops.count('c')==4 and ops[-1] in ('h','c')):
            marks.append((0xE5E7,curve['x0'],(curve['top']+curve['bottom'])/2,curve['width']))
    vertical=[l for l in page.lines if above(l) and l['width']<.06*sp and .55*sp<l['height']<1.35*sp]
    for line in vertical:
        x,y=line['x0'],(line['top']+line['bottom'])/2
        for arm in page.lines:
            if not (.55*sp<arm['width']<1.35*sp and arm['height']<.06*sp):
                continue
            if abs((arm['x0']+arm['x1'])/2-x)<.09*sp and abs(arm['top']-y)<.09*sp:
                marks.append((0xE5E5,arm['x0'],y,arm['width']))
                break
    for code,x,y,width in marks:
        if any(g['code']==code and abs(g['x']-x)<sp and abs(g['y']-y)<sp for g in symbols):
            continue
        if any(g['code'] in (0xE0A9,0xE0B3,0xE0DB) and abs(g['x']-x)<1.45*sp
               and y<g['y']<y+8*sp for g in symbols):
            yield dict(code=code,x=x,y=y,width=width,size=4*sp)
