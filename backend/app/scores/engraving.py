"""Relationships between printed MS4 objects, rhythmic groups and kit voices."""
from collections import Counter, defaultdict
from fractions import Fraction
from statistics import median

from .importer import FLAGS, HEADS, RESTS


def scaled_layout(page):
    """pdfminer transforms path points but stores line width in user space."""
    from copy import copy
    from math import sqrt
    from pdfminer.pdfinterp import PDFPageInterpreter
    from pdfplumber.page import PDFPageAggregatorWithMarkedContent

    class StrokeAggregator(PDFPageAggregatorWithMarkedContent):
        def paint_path(self, gstate, stroke, fill, evenodd, path):
            if stroke and sum(op[0]=='m' for op in path)==1:
                a,b,c,d,_,_=self.ctm
                gstate=copy(gstate)
                gstate.linewidth*=sqrt(abs(a*d-b*c))
            super().paint_path(gstate,stroke,fill,evenodd,path)

    device=StrokeAggregator(page.pdf.rsrcmgr,pageno=page.page_number,laparams=page.pdf.laparams)
    PDFPageInterpreter(page.pdf.rsrcmgr,device).process_page(page.page_obj)
    page._layout=device.get_result()


def swing_equation(page, top):
    """Two short equals strokes between a double beam and a triplet bracket."""
    rects = [r for r in page.rects if r['bottom'] < top and r['width'] > 3*r['height'] > 0]
    for a in rects:
        w = a['width']
        if not any(abs(b['x0']-a['x0']) < .1 and abs(b['width']-w) < .1
                   and .2*w < b['top']-a['top'] < .7*w for b in rects):
            continue
        beams = [r for r in rects if 0 < a['x0']-r['x1'] < w and
                 w < r['width'] < 2*w and 0 < a['top']-r['top'] < 2*w]
        heads = [c for c in page.curves if c['x0'] > a['x1'] and
                 c['x1'] < a['x1']+4*w and abs(c['top']-a['top']) < .5*w
                 and .4*w < c['width'] < w]
        if len(beams)==2 and len(heads)==2:
            return [a['x0'],a['top']]


def glyph_atlas(page):
    from io import BytesIO
    from pdfminer.pdftypes import resolve1
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    atlas={}
    for ref in resolve1(page.page_obj.resources.get('Font',{})).values():
        spec=resolve1(ref)
        name=str(spec.get('BaseFont','')).split('+')[-1].strip("/'")
        music=name in ('Leland','LelandText','Bravura','BravuraText')
        if not music and name not in ('Edwin-Roman','Edwin-Bold','Edwin-Italic','Edwin-BoldItalic'):continue
        descendant=resolve1(spec.get('DescendantFonts',[]))
        if not descendant or str(resolve1(descendant[0]).get('CIDToGIDMap'))!="/'Identity'":continue
        f=page.pdf.rsrcmgr.get_font(getattr(ref,'objid',None),spec)
        if not f.fontfile or not f.unicode_map:continue
        with TTFont(BytesIO(f.fontfile.get_data())) as font:
            glyphs=font.getGlyphSet()
            for gid,ch in f.unicode_map.cid2unichr.items():
                if len(ch)!=1 or (music and not 0xe000<=ord(ch)<=0xf8ff):continue
                pen=SVGPathPen(glyphs);glyphs[font.getGlyphName(gid)].draw(pen)
                atlas[str(ord(ch)) if music else f'{f.fontname}/{ord(ch)}']=[font['head'].unitsPerEm,pen.getCommands()]
    return atlas


def path_usage(page,staff,bar):
    """Attribute each local vector primitive to an engraving object."""
    x0,top,x1,bottom=bar['source_rect']
    space=staff['space']
    rows=bar['rhythm']
    stems={tuple(r['stem']) for r in rows if r.get('stem')}
    stems.update(tuple(g['stem']) for h in bar['hits'] for g in h.get('graces',[]) if g.get('stem'))
    beams={(a,b) for r in rows for a,b,_ in r.get('beam_spans',[])}
    ties={tuple(shape['rect']) for shape in bar.get('tie_shapes',[])}
    result=[]
    for index,obj in enumerate((*page.lines,*page.rects,*page.curves)):
        a,b,y,z=(obj[k] for k in ('x0','x1','top','bottom'))
        if b<x0-.15 or a>x1+.15 or z<top or y>bottom:continue
        if a<=x0 and b>=x1 and y<=top and z>=bottom:continue
        if b-a>.15 and min(x1,b)-max(x0,a)<.08:continue
        role=None
        if (a,y,z) in stems:role='stem'
        elif (a,b) in beams:role='beam'
        elif (a,y,b,z) in ties:role='tie/slur'
        elif abs(z-y)<.2 and any(abs(y-staff['top']-i*space)<.2 for i in range(5)) and b-a>x1-x0-.5:role='staff'
        elif b-a<.2 and min(abs(a-x0),abs(a-x1))<space and abs(z-y-4*space)<space:role='barline'
        elif bar.get('multi_measure_rest') and abs((z+y)/2-staff['top']-2*space)<.3*space:role='multi-rest'
        elif any('path' in entry and abs(entry['xy'][0]-a)<.01 and abs(entry['xy'][1]-(y+z)/2)<.01 for entry in bar['symbol_usage']):role='parenthesis'
        elif z-y<.2 and space<b-a<4*space and any(abs(h['source_xy'][1]-y)<space and a-space<h['source_xy'][0]<b for h in bar['hits']):role='ledger-line'
        if not role and obj['object_type']=='line':
            if b-a<.2 and abs(y-staff['top'])<space*.15 and abs(z-staff['bottom'])<space*.15:
                role='barline'
            elif any(a-space < g['source_xy'][0] < b+space and
                     abs(g['source_xy'][1]-(y+z)/2)<3*space
                     for h in bar['hits'] for g in h.get('graces',[])) and .6*space<b-a<2*space and .5*space<z-y<2*space:
                role='grace-slash'
        if not role and obj['object_type']=='rect' and not obj.get('fill') and z<staff['top'] and b-a>space*2:
            role='text-frame'
        ops=[p[0] for p in obj.get('path',[])]
        if not role and ops == ['m','c','l','c','l','c','l','c','l','h'] and b-a > 2*space:
            if any(a < ch['x0'] < b and y < page.height-ch['matrix'][5] < z
                   and any(letter.isalpha() for letter in ch['text']) for ch in page.chars):
                role='text-frame'
        if not role and ops == ['m','l'] and b-a > 4*space and 0 < z-y < space:
            ends=obj['pts']
            if any(other is not obj and abs(other['x0']-a)<.1 and abs(other['x1']-b)<.1
                   and abs(other['height']-(z-y))<.1 and len(other['pts'])==2
                   and sum(abs(v[1]-w[1])<.1 for v,w in zip(sorted(ends),sorted(other['pts'])))==1
                   for other in page.lines):
                role='hairpin'
        if not role and ops == ['m','l','l','l','l','h'] and .8*space<b-a<1.6*space:
            if any(h.get('tremolo_slashes') and abs((a+b)/2-st[0])<.15*space and st[1]<y<z<st[2]
                   for h in bar['hits'] for st in stems if abs(h['group_x']-st[0])<space*2):
                role='tremolo'
        if (not role and bar.get('ending') and ops in (['m','l','l'],['m','l','l','l'])
                and z<staff['top'] and b-a>space*4 and space<z-y<space*4):
            role='volta-bracket'
        if not role and ops==['m','l','l'] and b-a>space*4 and z-y<space*2:
            role='hairpin'
        if not role and any(r.get('tuplet_count') and a-space<r['x']<b+space for r in rows):role='tuplet-bracket'
        path=obj.get('path',[])
        if role=='beam':
            path=[('m',obj['pts'][0]),*[('l',p) for p in obj['pts'][1:]],('h',)]
        commands=' '.join(('Z' if cmd=='h' else cmd.upper())+' '.join(f'{v:.4f}' for point in points for v in point) for cmd,*points in path)
        result.append(dict(object_id=index,center=[(a+b)/2,(y+z)/2],role=role,d=commands,fill=bool(obj.get('fill')),stroke=obj['linewidth'] if obj.get('stroke') else None))
    bar['paths']=result


def assign_parentheses(page, staff, bar, heads, widths, ledger):
    space = staff['space']
    sides = {}
    for c in page.curves:
        if not staff['x0'] <= c['x0'] < staff['x1'] or not staff['top']-3*space < c['top'] < staff['bottom']+2*space:
            continue
        path = c.get('path', [])
        if ([p[0] for p in path] != ['m','c','c','h'] or c['width'] > .15*space
                or not .7*space < c['height'] < 2.3*space):
            continue
        x = c['x0']
        side = 'left' if path[1][1][0] < x else 'right'
        y = (c['top']+c['bottom'])/2
        nearby = [h for h in heads if abs(h['source_xy'][1]-y)<.3*space and
                  (0 <= h['source_xy'][0]-x < space if side=='left' else 0 <= x-h['source_xy'][0]-widths.get(tuple(h['source_xy']),0) < space)]
        ledger.append(dict(path=side,xy=[x,y],uses=len(nearby)))
        if len(nearby)==1:
            h=nearby[0]
            sides.setdefault(id(h),[]).append(side)
    for h in heads:
        if id(h) in sides:
            h['parenthesis_paths']=sides[id(h)]
            if sorted(sides[id(h)])==['left','right']:
                h['ghost']=True
            else:
                bar['review'].append(dict(reason='괄호 한 쌍을 확인해 주세요',xy=h['source_xy']))


def audit_bar(page, staff, bar):
    space = staff['space']
    bar['engraved'] = True
    heads = [*bar['hits'], *bar.get('tie_continuations', [])]
    claims = Counter(tuple(h['source_xy']) for h in heads)
    claims.update(tuple(g['source_xy']) for h in heads for g in h.get('graces', []))
    ledger = []
    for g in bar['symbols']:
        if g['code'] not in HEADS | set(RESTS):
            continue
        if not staff['top']-3*space <= g['y'] <= staff['bottom']+3*space:
            continue
        count = (claims[g['x'],g['y']] if g['code'] in HEADS else
                 sum(r['heads']==0 and not r.get('implicit') and abs(r['x']-g['x'])<.01 for r in bar['rhythm']))
        ledger.append(dict(code=hex(g['code']), xy=[g['x'],g['y']], uses=count))
    widths={(g['x'],g['y']):g['width'] for g in bar['symbols'] if g['code'] in HEADS}
    assign_parentheses(page,staff,bar,heads,widths,ledger)
    # Compare only principal heads of the same shape and staff. Grace heads
    # already have an explicit parent and must not be mistaken for ghost notes.
    by_shape = defaultdict(list)
    for h in heads:
        width = widths.get(tuple(h['source_xy']))
        if width:
            by_shape[h['source_head']].append((h, width))
    for peers in by_shape.values():
        if len(peers) < 3:
            continue
        typical = median(width for _, width in peers)
        for h, width in peers:
            same_step=[(other,w) for other,w in peers if other['source_step']==h['source_step']]
            cue_pattern=(len({other.get('group_x') for other,_ in same_step})>=2 and
                         all(w<.8*typical and any(regular.get('group_x')==other.get('group_x') and
                             regular['source_step']!=other['source_step'] and large>=.8*typical
                             for regular,large in peers) for other,w in same_step))
            if width < .8 * typical and not h.get('ghost') and not cue_pattern:
                bar['review'].append(dict(reason='작은 음표 머리의 괄호 여부를 확인해 주세요', xy=h['source_xy']))
    bar['symbol_usage']=ledger
    path_usage(page,staff,bar)
    x0,top,x1,bottom=bar['source_rect']
    bar['engraving_text']=[dict(text=c['text'],x=c['x0'],y=page.height-c['matrix'][5],size=c['size'],font=c['fontname'])
        for c in page.chars if c['x1']>=x0 and c['x0']<x1 and top-c['size']<=page.height-c['matrix'][5]<=bottom+c['size']
        and not any(0xe000<=ord(ch)<=0xf8ff for ch in c['text'])]
    if any(obj['uses']!=1 for obj in ledger):
        bar['review'].append(dict(reason='음표·쉼표·괄호의 사용 횟수를 확인해 주세요'))


TOMS = {1: ('윗칸','high_tom'), 2: ('둘째 줄','mid_tom'), 4: ('셋째 줄','floor_tom'),
        5: ('셋째 칸','floor_tom'), 6: ('넷째 줄','floor_tom')}
ROUND_HEADS = ['0xe0a2','0xe0a3','0xe0a4']


def assign_paths(bars):
    """Review an unidentified path only in its owning bar, including overlap between systems."""
    appearances=defaultdict(list)
    for bar in bars:
        for obj in bar['paths']:
            appearances[obj['object_id']].append((obj,bar))

    def priority(pair):
        obj,bar=pair
        x,y=obj['center']
        left,top,right,bottom=bar['staff_rect']
        return (obj['role'] is None,not left<=x<=right,abs(y-(top+bottom)/2))

    for pairs in appearances.values():
        owner,bar=min(pairs,key=priority)
        for obj,_ in pairs:obj['owner']=obj is owner
        if not owner['role'] and not any(r.get('reason')=='용도가 확정되지 않은 경로가 있어요' for r in bar['review']):
            bar['review'].append(dict(reason='용도가 확정되지 않은 경로가 있어요'))


def printed_kit(page, staffs, symbols):
    """Only accept named instruments on a separate, explicitly labelled kit row."""
    import re
    words=page.extract_words()
    headings=[w for w in words if w['text'].lower() in ('범례','legend','key')]
    result={}
    legend_rows=[]
    names={'high':'high_tom','high tom':'high_tom','하이탐':'high_tom','하이 탐':'high_tom',
           'mid':'mid_tom','mid tom':'mid_tom','미드탐':'mid_tom','미드 탐':'mid_tom',
           'floor':'floor_tom','floor tom':'floor_tom','플로어탐':'floor_tom','플로어 탐':'floor_tom'}
    for staff in staffs:
        space=staff['space']
        if not any(0 <= staff['top']-w['bottom'] < 8*space and
                   staff['x0']-4*space < w['x0'] < staff['x1'] for w in headings):continue
        heads=[g for g in symbols if hex(g['code']) in ROUND_HEADS and
               staff['x0']<=g['x']<staff['x1'] and staff['top']<=g['y']<=staff['bottom']]
        labels=[w for w in words if staff['bottom']<=w['top']<staff['bottom']+5*space]
        matches={}
        for w in labels:
            name=names.get(re.sub(r'[-_]',' ',w['text'].lower()))
            if not name:continue
            center=(w['x0']+w['x1'])/2
            nearby=[g for g in heads if abs(g['x']+g['width']/2-center)<3*space]
            if len(nearby)==1:
                step=round(2*(nearby[0]['y']-staff['top'])/space)
                matches.setdefault(step,set()).add(name)
        if matches and all(len(v)==1 for v in matches.values()):
            result.update({k:next(iter(v)) for k,v in matches.items()})
            legend_rows.append(staff)
    return result,legend_rows


def kit_questions(bars, legend=None, *, legacy=False):
    questions = {}
    tom_part = legacy and any(h['instrument'].endswith('_tom') for b in bars for h in b['hits'])
    for bar in bars:
        for h in [*bar['hits'],*bar.get('tie_continuations',[])]:
            step = h.get('source_step')
            snare = tom_part and h['instrument'] == 'snare' and step == 3
            if (step not in TOMS and not snare) or h.get('source_head') not in ROUND_HEADS:
                continue
            label, default = ('스네어 높이', 'snare') if snare else TOMS[step]
            if legacy and not snare and not h['instrument'].endswith('_tom'):
                continue
            if legend and step in legend:
                h['instrument']=legend[step]
                continue
            h['instrument']=default
            if step not in questions:
                questions[step]=dict(id=f'tom_{step}',step=step,heads=ROUND_HEADS,
                    prompt=f'{label}의 둥근 음표는 어느 드럼인가요?' if legacy else f'{label}의 둥근 음표는 어느 탐인가요?',
                    choices=['high_tom','mid_tom','floor_tom'] + (['snare'] if legacy else []),
                    default=default,answer=None,example=dict(page=bar['page'],xy=h['source_xy'],staff=bar['staff_rect']))
    return list(questions.values())


def performance(bar, swung):
    for h in [*bar['hits'],*bar.get('tie_continuations',[])]:
        pos=Fraction(h['nominal_start'])
        group=next((r for r in bar['rhythm'] if r['voice']==h['voice'] and r['x']==h['group_x'] and not r.get('implicit')), {})
        if swung and pos % Fraction(1,2)==Fraction(1,4) and not group.get('tuplet_count'):
            pos+=Fraction(1,12)
        h['played_start']=str(pos)

def audit_controls(bar):
    rows=bar['rhythm']
    heads=[*bar['hits'],*bar.get('tie_continuations',[])]
    claims=Counter(tuple(xy) for h in heads for xy in h.get('hat_mark_xy',[]))
    claims.update(tuple(xy) for r in rows for xy in r.get('dot_xy',[]))
    space=(bar['staff_rect'][3]-bar['staff_rect'][1])/4
    for g in bar['symbols']:
        code=g['code']
        if code in HEADS or code in RESTS:continue
        xy=g['x'],g['y']
        if code in (0xe5e5,0xe5e7,0xe1e7):uses=claims[xy]
        elif code in FLAGS:
            stems=[r['stem'] for r in rows if r.get('stem')]
            stems.extend(g['stem'] for h in heads for g in h.get('graces',[]) if g.get('stem'))
            uses=sum(abs(st[0]-xy[0])<space*.6 and abs(st[2 if code%2 else 1]-xy[1])<space*.6 for st in stems)
        elif 0xe080<=code<=0xe089:
            uses=int(bool(bar.get('multi_measure_rest')) or any(abs(other['x']-xy[0])<space*.2 and
                abs(abs(other['y']-xy[1])-2*space)<space*.3 for other in bar['symbols'] if 0xe080<=other['code']<=0xe089))
        elif code in (0xe069,0xe050,0xeca5):uses=1  # printed clef or tempo unit
        elif code in (0xe047,0xe048):uses=int(bool(bar.get('segno') or bar.get('coda') or bar.get('to_coda')))
        elif code in (0xe040,0xe041,0xe044):uses=int(bool(bar.get('repeat_start') or bar.get('repeat_end')))
        elif code in (0xe500,0xe501,0xe502):uses=int(bool(bar.get('repeat_previous')))
        elif code in (0xe4a0,0xe4a1):uses=sum(bool(h.get('accent')) and abs(h['source_xy'][0]-xy[0])<space*.9 for h in heads)
        elif code in (0xe0f5,0xe0f6):uses=sum(bool(h.get('ghost')) and abs(h['source_xy'][0]-xy[0])<2.5*space for h in heads)
        elif 0xe220<=code<=0xe222:uses=sum(bool(h.get('tremolo_slashes')) and abs(h['source_xy'][0]-xy[0])<space*.9 for h in heads)
        else:uses=0
        bar['symbol_usage'].append(dict(code=hex(code),xy=list(xy),uses=uses,control=True))


def assign_controls(bars):
    candidates=defaultdict(list)
    for bar in bars:
        for entry in bar['symbol_usage']:
            if entry.get('control'):
                key=(bar['page'],entry['code'],*entry['xy'])
                candidates[key].append((entry,bar))
    for pairs in candidates.values():
        used={tuple(b['staff_rect']) for e,b in pairs if e['uses']}
        y=pairs[0][0]['xy'][1]
        _,nearest=min(pairs,key=lambda pair:abs(y-(pair[1]['staff_rect'][1]+pair[1]['staff_rect'][3])/2))
        for entry,bar in pairs:
            entry['owner']=tuple(bar['staff_rect']) in used if used else bar['staff_rect']==nearest['staff_rect']
            if entry['owner'] and (entry['uses']!=1 or len(used)>1):
                bar['review'].append(dict(reason='기호와 음표의 연결을 확인해 주세요',xy=entry['xy']))


def review_repeated_ghosts(bars):
    """Require two independent written examples of the exact same pattern."""
    patterns = defaultdict(list)
    for bar in bars:
        heads = sorted(bar['hits'], key=lambda h: (h['voice'], h['nominal_start'], h['source_step'], h['source_head']))
        if not heads:
            continue
        fingerprint = tuple((h['voice'], h['nominal_start'], h['duration_quarters'], h['source_step'], h['source_head'])
                            for h in heads)
        patterns[bar['time_signature'], fingerprint].append((bar, heads))
    for examples in patterns.values():
        if len(examples) < 3:
            continue
        for column in zip(*(heads for _, heads in examples)):
            ordinary = [i for i, h in enumerate(column) if not h.get('ghost')]
            if len(ordinary) == 1:
                index = ordinary[0]
                examples[index][0]['review'].append(dict(
                    reason='같은 패턴의 다른 마디에 있는 괄호가 이 음표에도 필요한지 확인해 주세요',
                    xy=column[index]['source_xy']))


def review_neighboring_patterns(bars):
    """Compare variants only between matching written neighbors and rhythmic voices."""
    _review_scan_columns(bars)
    patterns=defaultdict(list)
    fingerprints=[]
    for bar in bars:
        notes=[*bar['hits'],*bar.get('tie_continuations',[])]
        fingerprints.append(tuple(sorted((h.get('voice'),h.get('nominal_start'),h['source_step'],h['source_head'])
                                         for h in notes)))
    for i in range(1,len(bars)-1):
        b=bars[i]
        if not fingerprints[i-1] or not fingerprints[i+1] or b.get('repeat_previous'):
            continue
        rhythm=tuple((r.get('voice'),r['position'],r['duration']) for r in b['rhythm'])
        patterns[b['time_signature'],fingerprints[i-1],rhythm,fingerprints[i+1]].append(i)
    for examples in patterns.values():
        counts=Counter(fingerprints[i] for i in examples)
        common,n=counts.most_common(1)[0]
        if len(counts)!=2 or n<3 or min(counts.values())!=1:
            continue
        for i in examples:
            actual=fingerprints[i]
            if counts[actual]!=1:
                continue
            minus=Counter(common)-Counter(actual)
            plus=Counter(actual)-Counter(common)
            if sum(minus.values())<=1 and sum(plus.values())<=1:
                bars[i]['review'].append(dict(reason='같은 앞뒤 마디와 리듬에서 머리 하나의 차이를 확인해 주세요'))


def _review_scan_columns(bars):
    """Compare one atypical attack with nearby copies of its exact rhythmic grid."""
    groups = defaultdict(list)
    for bar in bars:
        if not bar.get('scan_geometry') or bar.get('repeat_previous'):
            continue
        grid = tuple((r.get('voice'),r['position'],r['duration'],bool(r['heads'])) for r in bar['rhythm'])
        notes = [*bar['hits'],*bar.get('tie_continuations',[])]
        pattern = tuple(sorted((h['voice'],h['nominal_start'],h['source_step']) for h in notes))
        groups[bar['time_signature'],grid].append((bar,pattern))
    for examples in groups.values():
        counts = Counter(p for _,p in examples)
        common, count = counts.most_common(1)[0]
        if count<4:
            continue
        expected = Counter(common)
        for bar,pattern in examples:
            if counts[pattern]!=1 or abs(len(pattern)-len(common))!=1:
                continue
            actual = Counter(pattern)
            if (actual-expected).total()+(expected-actual).total()!=1:
                continue
            neighbors = [b['source_measure'] for b,p in examples if p==common
                         and abs(b['source_measure']-bar['source_measure'])<=8]
            if len(neighbors)>=2:
                bar['review'].append(dict(reason='가까운 마디의 같은 리듬과 음표 머리 하나가 달라요',
                                          comparison_measures=neighbors))
