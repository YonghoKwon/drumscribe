"""Deterministic vector percussion reader. No references, audio or model access.

SMuFL glyph origins are the notehead centres vertically (font bounding boxes
are not). MuseScore exports each measure's five staff segments separately.
All unresolved geometry is retained for review rather than silently discarded.
"""
from collections import Counter, defaultdict
from copy import deepcopy
from fractions import Fraction as F
import re

HEADS = {0xE0CF, 0xE0A2, 0xE0A3, 0xE0A4, 0xE0A9, 0xE0B3, 0xE0DB, 0xE0BE, 0xE0BF}
RESTS = {0xE4E3: F(4), 0xE4E4: F(2), 0xE4E5: F(1), 0xE4E6: F(1,2), 0xE4E7: F(1,4), 0xE4E8: F(1,8)}
FLAGS = {0xE240: 1, 0xE241: 1, 0xE242: 2, 0xE243: 2, 0xE244: 3, 0xE245: 3}
KNOWN = HEADS | set(RESTS) | set(FLAGS) | set(range(0xE080, 0xE08A)) | {
    0xE4A2, 0xE4A3, 0xE4AC, 0xE4AD, 0xE069, 0xE1E7, 0xE4A0, 0xE4A1, 0xE5E5, 0xE5E7, 0xE0F5, 0xE0F6,
    0xE220, 0xE221, 0xE222, 0xE500, 0xE501, 0xE502, 0xE044, 0xE045,
    0xE040, 0xE041, 0xE046, 0xE047, 0xE048, 0xECA5, 0xE050,
}
NORMAL = {1: 'high_tom', 2: 'mid_tom', 3: 'snare', 5: 'floor_tom', 7: 'kick'}


class UnsupportedPDF(ValueError):
    pass


class NoNotes(UnsupportedPDF):
    """A page without staves or notes this reader knows."""


def _glyphs(page):
    result = []
    for c in page.chars:
        if len(c['text']) != 1:
            continue
        code = ord(c['text'])
        if 0xE000 <= code <= 0xF8FF:
            result.append(dict(code=code, x=c['x0'], y=page.height-c['matrix'][5],
                               size=c['size'], width=c['width']))
            if code == 0xE0DB and c['fontname'].split('+')[-1] == 'MScore':
                result[-1]['head_shape'] = 'wavy_diamond'
            if c.get('outline_whole'):result[-1]['outline_whole']=True
            if getattr(page,'outline_printer',False):result[-1]['printer']=True
    return result


def _staffs(page):
    groups = defaultdict(list)
    for line in page.lines:
        if line['width'] > 25 and line['height'] < .15:
            groups[round(line['x0'],1), round(line['x1'],1)].append(line['top'])
    result = []
    for (x0,x1), ys in groups.items():
        ys = sorted(set(round(y,2) for y in ys))
        i = 0
        while i+4 < len(ys):
            five = ys[i:i+5]; gaps = [b-a for a,b in zip(five,five[1:])]
            if min(gaps)>1 and max(gaps)-min(gaps)<.12:
                result.append(dict(x0=x0,x1=x1,top=five[0],bottom=five[-1],space=sum(gaps)/4))
                i += 5
            else:
                i += 1
    return sorted(result, key=lambda b:(b['top'],b['x0']))


def _stems(page, staff):
    minimum=.8 if getattr(page,'musescore4',False) else 1.6
    return [l for l in page.lines if l['width']<.3 and staff['space']*minimum<l['height']<staff['space']*12
            and staff['x0']<l['x0']<staff['x1']
            and l['bottom']>staff['top']-staff['space']*8 and l['top']<staff['bottom']+staff['space']*6]


def _beam_count(page, stem, space, spans=None):
    # Beam polygons can slope. Interpolate their edge at the stem, rather than
    # using the polygon's bounding rectangle (which overcounts sloped beams).
    levels = []
    for p in [*page.rects, *page.curves]:
        if not p.get('fill') or p['width']<space*.8 or len(p['pts']) not in (4,5):
            continue
        x=stem['x0']
        # A tremolo stroke crosses the middle of a stem; a short beam hook
        # attaches at its end. Neither a tremolo nor a tie is a third beam.
        if p['width']<space*1.6 and min(abs(x-p['x0']),abs(x-p['x1']))>space*.3:
            continue
        if not p['x0']-.5 <= x <= p['x1']+.5:
            continue
        crosses=[]; pts=p['pts']
        for a,b in zip(pts,pts[1:]+pts[:1]):
            if abs(a[0]-b[0])>.1 and min(a[0],b[0])-.5<=x<=max(a[0],b[0])+.5:
                crosses.append(a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0]))
        if len(crosses)<2 or max(crosses)-min(crosses)>space*.85:
            continue
        y=sum(crosses)/len(crosses)
        if stem['top']-space*.4<=y<=stem['bottom']+space*.4 and min(abs(y-stem['top']),abs(y-stem['bottom']))<space*3:
            if not any(abs(y-other)<space*.3 for other in levels):
                levels.append(y)
                if spans is not None: spans.append([p['x0'], p['x1'], y])
    return len(levels)


def _head_duration(page, heads, symbols, stems, space):
    candidates=[];fallback=[]
    for h in heads:
        for stem in stems:
            dx=min(abs(stem['x0']-h['x']),abs(stem['x0']-(h['x']+h['width'])))
            dy=min(abs(stem['top']-h['y']),abs(stem['bottom']-h['y']))
            attached_scan=getattr(page,'scan_geometry',False) and stem['top']-space*.6<h['y']<stem['bottom']+space*.6
            inline_head=(getattr(page,'musescore4',False) and dx<space*.13 and
                         stem['top']<h['y']<stem['bottom'] and h['size']<space*3.3)
            if dx<space*.5 and (dy<space*.7 or attached_scan or inline_head):
                fallback.append((dx+dy*.3,stem))
                if getattr(page,'outline_printer',False) or getattr(page,'musescore4',False):
                    # In dense beams, a neighbouring head can overlap a stem
                    # on its wrong side. Up stems attach right, down left.
                    up=abs(stem['top']-h['y'])>abs(stem['bottom']-h['y'])
                    if not inline_head:dx=abs(stem['x0']-(h['x']+h['width'] if up else h['x']))
                if dx<space*.5:candidates.append((dx+dy*(.03 if attached_scan else .3),stem))
    if not candidates:candidates=fallback
    hollow = any(h['code'] in (0xE0A2,0xE0A3) or h.get('outline_whole') for h in heads)
    if not candidates:
        return F(4) if hollow else F(1), 0, None
    stem=min(candidates,key=lambda x:x[0])[1]
    beams=page.beam_count(stem,space,heads) if hasattr(page,'beam_count') else _beam_count(page,stem,space)
    for s in symbols:
        if s['code'] in FLAGS and abs(s['x']-stem['x0'])<space*.6 and stem['top']-space<s['y']<stem['bottom']+space:
            if getattr(page,'musescore4',False):
                anchor=min(heads,key=lambda h:min(abs(stem['top']-h['y']),abs(stem['bottom']-h['y'])))
                down=abs(stem['top']-anchor['y'])<abs(stem['bottom']-anchor['y'])
                if s['code']%2!=int(down):continue
                endpoint=stem['bottom'] if s['code']%2 else stem['top']
                if abs(s['y']-endpoint)>space*.6:continue
            beams=max(beams,FLAGS[s['code']])
    return (F(2) if hollow else F(1,2**beams)),beams,stem


def _instrument(h, staff, hat_position):
    if h.get('musescore4'):
        from .musescore4 import instrument
        return instrument(h,staff)
    step=round((h['y']-staff['top'])/(staff['space']/2))
    code=h['code']
    if code == 0xE0CF and step == 3:return 'side_stick' if h.get('printer') else 'snare'
    if code == 0xE0B3: return 'crash'
    if code == 0xE0DB: return 'ride_bell' if h.get('oblique') or h.get('solid_bell') or step>0 else 'closed_hat'
    if code in (0xE0BE,0xE0BF): return 'ride_bell'
    if code == 0xE0A9:
        if h.get('printer') and step<=-2:return 'crash'
        if step >= 9: return 'pedal_hat'
        if step == 3: return 'side_stick'
        # Initial neutral family; document mapping runs after all pages and
        # after open/close controls have supplied their semantic evidence.
        return 'closed_hat' if step in (-1,0) else 'ride'
    return NORMAL.get(step)


def _review(bar, reason, **details):
    bar['review'].append(dict(reason=reason,**details))


def _read_bar(page, staff, symbols, hat_position, signature, page_staffs=()):
    space=staff['space']; width=staff['x1']-staff['x0']
    bar=dict(page=page.page_number, source_rect=[staff['x0'], max(0,staff['top']-space*9),staff['x1'],staff['bottom']+space*5],
             staff_rect=[staff['x0'],staff['top'],staff['x1'],staff['bottom']], hits=[], review=[], rhythm=[], time_signature=signature)
    if getattr(page,'outline_printer',False):bar['outline_printer']=True
    symbols=[s for s in symbols if staff['x0']-.1<=s['x']<staff['x1']-.1 and staff['top']-space*10<s['y']<staff['bottom']+space*6]
    symbols=[s for s in symbols if s['code'] not in HEADS|set(RESTS) or staff['top']-space*3<=s['y']<=staff['bottom']+space*3]
    symbols=[s for s in symbols if s['code'] not in (0xE5E5,0xE5E7) or staff['top']-space*8<s['y']<staff['top']+space*1.5]
    if getattr(page,'scan_geometry',False):
        symbols=[s for s in symbols if abs(s.get('scan_staff_top',staff['top'])-staff['top'])<space*.4]
    marked_heads = {tuple(s['hat_owner']) for s in symbols if 'hat_owner' in s}
    bar['symbols']=symbols
    # Read ordinary text geometrically, including persistent hi-hat directions.
    splash_labels=[]
    ordinary=[c for c in page.chars if not any(0xE000<=ord(t)<=0xF8FF for t in c['text'])
              and staff['x0']<=c['x0']<staff['x1'] and staff['top']-space*10<c['bottom']<staff['top']+space*2]
    # Section labels at the system margin often straddle the left barline.
    leading=[c for c in page.chars if c['text'].isalpha() and c['x0']<staff['x0']
             and staff['x0']-space*.5<c['x1'] and any(a['text'].isalpha()
             and abs(a['top']-c['top'])<space*.2 and abs(a['x0']-c['x1'])<space*.5 for a in ordinary)]
    bar['text']=''.join(c['text'] for c in sorted([*leading,*ordinary],key=lambda c:(round(c['top']/3),c['x0'])))
    if not getattr(page,'musescore4',False):
        letters=sorted(ordinary,key=lambda c:(round(c['top']/3),c['x0']))
        line=''.join(c['text'] for c in letters)
        for match in re.finditer(r'<(?:spl|splash)>', line, re.I):
            first, last = letters[match.start()], letters[match.end()-1]
            splash_labels.append((first['x0'], last['x1']))
        for match in re.finditer(r'h[.,]?h[.,]?\s+(open|clos(?:e|ed))',line,re.I):
            anchor = letters[match.start()]['x0']
            # A boxed section label can displace its direction to the right
            # of the downbeat. Use the printed frame even for outlined text.
            for frame in page.curves:
                left_margin = 0 if getattr(page,'scan_geometry',False) else 2*space
                if (not frame.get('fill') and staff['x0']-left_margin <= frame['x0'] < staff['x0'] + 2*space
                        and frame['x1'] <= anchor < frame['x1'] + 4*space
                        and space*2 < frame['height'] < space*5 and frame['bottom'] < staff['top']
                        and frame['top'] <= page.height-letters[match.start()]['matrix'][5] <= frame['bottom']
                        and sum(c['text'].isalpha() and frame['x0'] <= c['x0'] < frame['x1']
                                and frame['top'] <= page.height-c['matrix'][5] <= frame['bottom']
                                for c in ordinary) >= 3):
                    bar['boxed_section_direction'] = True
                    break
            bar.setdefault('hat_directions',[]).append((anchor,
                'open_hat' if match[1].lower()=='open' else 'closed_hat'))
    if getattr(page,'scan_geometry',False) and not getattr(page,'musescore4',False):
        for match in re.finditer(r'(open|clos(?:ed?)?)\s*h[.,\s]*h',line,re.I):
            bar.setdefault('hat_directions',[]).append((letters[match.start()]['x0'],
                'open_hat' if match[1].lower()=='open' else 'closed_hat'))
            bar['direction_first'] = True
    if hasattr(page,'hat_directions'):
        directions = page.hat_directions(staff)
        if directions:
            bar['hat_directions'] = directions
            if hasattr(page,'framed_direction') and page.framed_direction(staff,directions[0][0]):
                bar['boxed_section_direction'] = True
            if any(c.get('direction_first') and (c['anchor']/3,'open_hat') in directions
                   and staff['top']-10*space<c['y']/3<staff['top'] for c in page.labels):
                bar['direction_first'] = True
    if hasattr(page,'label_text'):bar['text']+=' '+page.label_text(staff)
    # Time signature digits have a common x and occupy two separate staff rows.
    digits=[s for s in symbols if 0xE080<=s['code']<=0xE089
            and staff['top']-space*.5 <= s['y'] <= staff['bottom']+space*.5]
    if digits:
        upper=sorted((s for s in digits if s['y']<staff['top']+space*2),key=lambda s:s['x'])
        lower=sorted((s for s in digits if s['y']>=staff['top']+space*2),key=lambda s:s['x'])
        if upper and lower: bar['time_signature']=f'{int("".join(str(s["code"]-0xE080) for s in upper))}/{int("".join(str(s["code"]-0xE080) for s in lower))}'
        else: _review(bar,'박자표를 확인해 주세요')
    n,d=map(int,bar['time_signature'].split('/')); expected=F(n*4,d)
    for s in symbols:
        if s['code'] == 0xE52B:
            bar.setdefault('dynamics', []).append(dict(value='pp', x=s['x']))
        elif s['code'] not in KNOWN: _review(bar,'읽지 못한 기호', code=hex(s['code']), x=s['x'], y=s['y'])
    stems=_stems(page,staff)
    heads=sorted((s for s in symbols if s['code'] in HEADS),key=lambda s:s['x'])
    rests=[s for s in symbols if s['code'] in RESTS]
    groups=[]
    for h in heads:
        if groups and abs(groups[-1]['x']-h['x'])<space*1.35 and any(abs(h['y']-a['y'])<space*.6 for a in groups[-1]['heads']):
            # Adjacent staff steps displace a chord head to the other side of
            # the same stem; they must not advance the rhythmic cursor twice.
            nearby_stems=[s for s in stems if min(abs(s['top']-h['y']),abs(s['bottom']-h['y']))<space*3 and h['x']-space*.5<s['x0']<h['x']+space*1.8]
            shared=any(min(abs(s['x0']-a['x']),abs(s['x0']-a['x']-a['width']))<space*.5 for s in nearby_stems for a in groups[-1]['heads'])
        else: shared=False
        if groups and (getattr(page,'outline_printer',False) or getattr(page,'musescore4',False) or getattr(page,'scan_geometry',False)):
            stem=_head_duration(page,[h],symbols,stems,space)[2]
            previous_stems=[_head_duration(page,[a],symbols,stems,space)[2] for a in groups[-1]['heads']]
            shared=stem is not None and any(other is stem for other in previous_stems)
        if groups and not shared:
            # Adjacent pitches may share one stem with a head on each side.
            for left in groups[-1]['heads']:
                if left['code'] not in (0xe0a9,0xe0b3) or h['code'] not in (0xe0a9,0xe0b3):
                    continue
                if not (space*.3 < abs(left['y']-h['y']) < space*.7
                        and abs(left['x']+left['width']-h['x']) < space*.3):
                    continue
                shared=any(abs(st['x0']-h['x']) < space*.3 and
                           st['top']-space*.55 <= min(left['y'],h['y']) and
                           max(left['y'],h['y']) <= st['bottom']+space*.55 for st in stems)
                if shared:break
        close=groups and abs(groups[-1]['x']-h['x'])<space*.48
        if getattr(page,'musescore4',False) and groups:
            # Simultaneous heads can be displaced, but adjacent notes on
            # different stems must never become a chord by x alone.
            close=close and abs(groups[-1]['x']-h['x'])<space*.1
        if groups and (close or shared):
            groups[-1]['heads'].append(h)
        else: groups.append(dict(x=h['x'],heads=[h]))
    for s in rests: groups.append(dict(x=s['x'],heads=[],rest=s))
    groups.sort(key=lambda g:g['x'])
    # Tuplet numerals are centred above one continuous primary beam. Require
    # that geometry; measure numbers and lyric digits are not tuplets.
    tuplet_ranges=[]
    def fits_tuplet(members,count):
        if len(members)==count:
            return True
        if not 1<len(members)<count*2:
            return False
        durations=[_head_duration(page,g['heads'],symbols,stems,space)[0] if g['heads']
                   else RESTS[g['rest']['code']] for g in members]
        # An explicit span can contain a quarter and an eighth in place of
        # three eighths, or four sixteenths and an eighth in a sextuplet.
        return len(set(durations))>1 and any(sum(durations) == count*unit for unit in set(durations))

    for c in ordinary:
        if c['text'] not in ('3','5','6','7'):continue
        cx=(c['x0']+c['x1'])/2;cy=page.height-c['matrix'][5]
        shapes=[p for p in [*page.rects,*page.curves] if p.get('fill') and p['width']>space*2
                and p['x0']<=cx<=p['x1'] and 0<p['top']-cy<space*4 and p['height']<space*3]
        matched_beam = False
        if shapes:
            shape=min(shapes,key=lambda p:abs((p['x0']+p['x1'])/2-cx)+abs(p['top']-cy))
            members=[g for g in groups if shape['x0']-space*1.5<=g['x']<=shape['x1']]
            count=int(c['text'])
            if fits_tuplet(members,count):
                matched_beam = True
                if any(other['x0']<=shape['x0']+space*.25 and other['x1']>shape['x1']+space
                       and abs(other['top']-shape['top'])<space*1.5 for other in shapes):
                    _review(bar,'잇단음 숫자 아래 두 빔의 끝이 달라 범위를 확인해 주세요',x=cx)
                tuplet_ranges.append((members[0]['x']-.1,members[-1]['x']+.1,F(2 if count==3 else 4,count),count))
        if not matched_beam and not getattr(page,'musescore4',False):
            # MS3 exports each half of the bracket as a stroked L-shaped path.
            halves=[p for p in page.curves if [op[0] for op in p.get('path',[])]==['m','l','l']
                    and not p.get('fill') and .5*space<p['height']<1.5*space and p['width']>space
                    and abs(cy-p['top'])<space*2]
            for left in halves:
                for right in halves:
                    if not (cx-space*2<left['x1']<cx<right['x0']<cx+space*2
                            and abs(left['top']-right['top'])<space*.3):continue
                    members=[g for g in groups if left['x0']-space*.4<=g['x']<=right['x1']]
                    if fits_tuplet(members,int(c['text'])):
                        tuplet_ranges.append((members[0]['x']-.1,members[-1]['x']+.1,
                                              F(2 if c['text']=='3' else 4,int(c['text'])),int(c['text'])))
    if getattr(page,'musescore4',False):
        from .musescore4 import bracket_tuplets
        tuplet_ranges.extend(bracket_tuplets(page,staff,groups,fits_tuplet))
    cursor=F(0); grace=[]
    for group in groups:
        hs=group['heads']; x=group['x']
        small=bool(hs) and all(h['size']<space*3.3 for h in hs)
        if hs: duration,beams,stem=_head_duration(page,hs,symbols,stems,space)
        else: duration,beams,stem=RESTS[group['rest']['code']],0,None
        if not hs and group['rest']['code']==0xE4E3 and len(groups)==1: duration=expected
        dot_limit=3.2 if getattr(page,'outline_printer',False) else 2.7
        dots=[s for s in symbols if s['code']==0xE1E7 and space*.5<s['x']-x<space*dot_limit and any(abs(s['y']-h['y'])<space for h in hs or [group.get('rest')])]
        # Dots belonging to chord members occupy the same horizontal column.
        # Two distinct columns mean a double dot, not two chord noteheads.
        dot_columns=[]
        for dot in sorted(dots,key=lambda s:s['x']):
            if not dot_columns or dot['x']-dot_columns[-1]>space*.35:dot_columns.append(dot['x'])
        base_duration=RESTS[group['rest']['code']] if not hs else duration
        tuplet_count=None
        tuplet_mark=None
        if dot_columns: duration*=2-F(1,2**len(dot_columns))
        for left,right,ratio,count in tuplet_ranges:
            if left<=x<=right:
                duration*=ratio
                members=[g['x'] for g in groups if left<=g['x']<=right]
                tuplet_count=count
                tuplet_mark='start' if x==members[0] else 'stop' if x==members[-1] else None
                break
        # MuseScore can shrink individual *rhythmic* heads in a normal beam
        # group. A normal-sized member on the same beam rules out grace time.
        if small and any(left<=x<=right for left,right,_,_ in tuplet_ranges):small=False
        slashed=False
        if small and stem:
            attached=[p for p in [*page.rects,*page.curves] if p.get('fill') and p['width']>space*2
                      and p['x0']-.5<=stem['x0']<=p['x1']+.5
                      and min(abs(p['top']-stem['top']),abs(p['bottom']-stem['bottom']))<space*2]
            slashed=any(line['x0']<stem['x0']<line['x1'] and
                        space*.5<line['width']<space*2 and space*.4<line['height']<space*1.5 and
                        stem['top']<=(line['top']+line['bottom'])/2<=stem['bottom'] for line in page.lines)
            if not slashed and not all(h.get('scan_grace') for h in hs) and any(p['x0']-space*1.5<=h['x']<=p['x1'] and h['size']>=space*3.3 for p in attached for h in heads):small=False
        if small:
            grace.extend(dict(h,slashed=slashed) for h in hs); continue
        bar['rhythm'].append(dict(x=x,position=str(cursor),duration=str(duration),beams=beams,heads=len(hs)))
        if getattr(page,'retain_notation',False) and not getattr(page,'musescore4',False):
            down=stem and hs and abs(stem['x0']-hs[0]['x'])<abs(stem['x0']-hs[0]['x']-hs[0]['width'])
            bar['rhythm'][-1].update(voice=2 if down else 1,base_duration=str(base_duration),
                                     dots=len(dot_columns),tuplet_count=tuplet_count)
        if getattr(page,'musescore4',False) or getattr(page,'retain_notation',False):
            spans=[]
            if stem: _beam_count(page,stem,space,spans)
            bar['rhythm'][-1].update(base_duration=str(base_duration), dots=len(dot_columns),
                dot_xy=[[d['x'],d['y']] for d in dots],tuplet_count=tuplet_count,tuplet_mark=tuplet_mark,stem=[stem['x0'],stem['top'],stem['bottom']] if stem else None,
                beam_spans=spans)
        strokes=[]
        if stem and hs:
            strokes=[p for p in page.curves if p.get('fill') and len(p['pts']) in (4,5,6)
                     and space*.8<p['width']<space*1.6 and space*.5<p['height']<space*1.4
                     and abs((p['x0']+p['x1'])/2-stem['x0'])<space*.15
                     and stem['top']<p['top']<p['bottom']<stem['bottom']]
        for h in hs:
            instrument=_instrument(h,staff,hat_position)
            if (h['x'],h['y']) in marked_heads and h['code'] in (0xE0A9,0xE0B3) and -1 <= round((h['y']-staff['top'])*2/space) <= 0:
                instrument = 'closed_hat'
            if instrument is None:
                _review(bar,'악기 위치를 확인해 주세요',x=h['x'],y=h['y']); continue
            nearby=[s for s in symbols if abs(s['x']-h['x'])<space*.9
                    and ('hat_owner' not in s or s['hat_owner']==[h['x'],h['y']])]
            hit=dict(instrument=instrument,tick=float(cursor*4),source_xy=[h['x'],h['y']],duration_quarters=str(duration),
                     source_head=hex(h['code']),source_step=round((h['y']-staff['top'])/(space/2)))
            if h['size'] < space*3.3:
                hit['small_head'] = True
            if getattr(page,'retain_notation',False) and not getattr(page,'musescore4',False):
                hit.update(voice=bar['rhythm'][-1]['voice'],played_start=str(cursor),
                           hat_marks=['+' if s['code']==0xE5E5 else '○' for s in nearby
                                      if s['code'] in (0xE5E5,0xE5E7) and instrument in ('closed_hat','open_hat')])
            if getattr(page,'musescore4',False) or getattr(page,'retain_notation',False):
                hit.update(nominal_start=str(cursor),group_x=x)
                hit['graces']=[]
                for g in grace:
                    if _instrument(g,staff,hat_position)!=instrument:continue
                    value,_,grace_stem=_head_duration(page,[g],symbols,stems,space)
                    hit['graces'].append(dict(source_xy=[g['x'],g['y']],source_head=hex(g['code']),
                        source_step=round((g['y']-staff['top'])/(space/2)),duration_quarters=str(value),
                        slashed=g['slashed'],stem=[grace_stem[k] for k in ('x0','top','bottom')] if grace_stem else None))
            if int(hit['tick'])==hit['tick']: hit['tick']=int(hit['tick'])
            if any(s['code'] in (0xE4A0,0xE4A1) and staff['top']-space*8<s['y']<staff['bottom']+space*3
                   and (not getattr(page,'musescore4',False) or h is min(hs,key=lambda a:abs(a['y']-s['y']))) for s in nearby):hit['accent']=True
            if any(s['code']==0xE0F5 for s in symbols if 0<h['x']-s['x']<space*1.3 and abs(h['y']-s['y'])<space*.55): hit['ghost']=True
            if any(_instrument(g,staff,hat_position)==instrument for g in grace): hit['flam']=True
            if instrument=='closed_hat' and any(s['code']==0xE5E7 for s in nearby):hit['instrument']='open_hat'
            if instrument in ('closed_hat','open_hat') and any(s['code']==0xE5E5 for s in nearby):hit['close_hat']=True
            tremolos=[s for s in nearby if 0xE220<=s['code']<=0xE222]
            tremolo_owner = min(hs, key=lambda head: head['y'])
            if h is tremolo_owner and 1<=len(strokes)<=3:
                hit['tremolo_slashes']=len(strokes)
            if h is tremolo_owner and tremolos:
                hit['tremolo_slashes']=tremolos[0]['code']-0xE220+1
                _review(bar,'트레몰로의 타격 수를 확인해 주세요',x=x)
            bar['hits'].append(hit)
        grace=[]; cursor+=duration
    if getattr(page,'retain_notation',False) or getattr(page,'musescore4',False):
        for x0, x1 in splash_labels:
            crosses = [h for h in bar['hits'] if h['source_head'] == '0xe0a9'
                       and x0-space < h['source_xy'][0]+.55*space < x1+space]
            if len(crosses) == 1:
                crosses[0].update(instrument='splash', named_cymbal=True)
            else:
                _review(bar,'스플래시 지시의 음표를 확인해 주세요', x=x0)
        for char in page.chars:
            if getattr(page,'scan_geometry',False) and char['text'] in ('L','R'):continue
            if char['text'] not in ('L','R','M') or not staff['x0']<=char['x0']<staff['x1']:continue
            if not (staff['bottom']<char['top']<staff['bottom']+space*4 or
                    staff['top']-space*6<char['bottom']<staff['top']):continue
            if char['text'] in ('L','R') and char['bottom'] < staff['top']:
                # A below-staff sticking can enter the following system's upper margin.
                if any(other['x0'] <= char['x0'] < other['x1']
                       and 0 < char['top']-other['bottom'] < min(4*other['space'], staff['top']-char['bottom'])
                       for other in page_staffs):
                    continue
            if any(c is not char and c['text'].isalpha() and abs(c['top']-char['top'])<space*.25 and
                   min(abs(c['x0']-char['x1']),abs(c['x1']-char['x0']))<space*.35 for c in page.chars):continue
            cx=(char['x0']+char['x1'])/2
            candidates=[h for h in bar['hits'] if h['instrument'] not in ('kick','pedal_hat') and abs(h['source_xy'][0]-cx)<space+max(0,char['x1']-char['x0'])/2]
            if char['text'] in ('L', 'R'):
                columns = sorted({h['group_x'] for h in candidates}, key=lambda x: abs(x-cx))
                if not columns or (len(columns)>1 and abs(columns[1]-cx)-abs(columns[0]-cx)<.2*space):
                    _review(bar,'손순서 글자에 대응하는 음표 열을 확인해 주세요',x=cx)
            if candidates:
                nearest=min(candidates,key=lambda h:(abs(h['source_xy'][0]-cx), h['source_xy'][1]))
                if nearest.get('sticking') is not None:
                    _review(bar,'같은 음표에 겹친 연주 표지를 확인해 주세요',x=cx)
                nearest['sticking']=char['text']
                if char['text'] == 'M' and abs(nearest['source_xy'][0]-cx) >= space:
                    _review(bar,'음표에서 옆으로 떨어진 M의 뮤트 대상을 확인해 주세요',x=cx)
                if char['text'] in ('L', 'R'):
                    nearest['hand_xy'] = [cx,char['top']]
        if not getattr(page,'musescore4',False):
            for g in symbols:
                if g['code'] not in (0xE5E5,0xE5E7):continue
                nearby=[h for h in bar['hits'] if abs(h['source_xy'][0]-g['x'])<space*1.35
                        or (h.get('hat_marks') and abs(h['source_xy'][0]-g['x'])<space*2.6
                            and any(other['code'] in (0xE5E5,0xE5E7) and other['code']!=g['code']
                                    and abs(other['x']-g['x'])<space*2.3 and abs(other['y']-g['y'])<space*.6
                                    for other in symbols))]
                if 'hat_owner' in g:
                    nearby = [h for h in nearby if h['source_xy']==g['hat_owner']]
                if not nearby:
                    _review(bar,'연결할 음표가 없는 하이햇 표지',x=g['x'],y=g['y'])
                if nearby:
                    # Prefer aligned columns, then the head nearest the mark.
                    def distance(hit):
                        hx,hy=hit['source_xy']
                        return ((hx-g['x'])**2 + (hy-g['y'])**2)**.5
                    nearest_column=min(abs(n['group_x']-g['x']) for n in nearby)
                    aligned=[h for h in nearby if abs(h['group_x']-g['x']) <= nearest_column+.2*space]
                    controls=[h for h in aligned if h['instrument'] in ('pedal_hat','closed_hat','open_hat')]
                    aligned=controls or aligned
                    aligned.sort(key=distance)
                    owner=aligned[0]
                    if len(aligned)>1 and distance(aligned[1])-distance(owner)<.2*space:
                        _review(bar,'하이햇 표지에 가까운 머리가 여럿이에요',xy=[g['x'],g['y']])
                    # A standalone + may cue a foot closure. An open sign
                    # without any cymbal in that attack column needs review.
                    if g['code']==0xE5E7 and not any(h['tick']==owner['tick'] and
                            h['instrument'] in ('closed_hat','open_hat','pedal_hat','ride','crash')
                            for h in nearby):
                        _review(bar,'하이햇 표지 아래에 하이햇 머리가 없어 적용 대상을 확인해 주세요',x=g['x'],y=g['y'])
                    mark='+' if g['code']==0xE5E5 else '○'
                    if mark not in owner['hat_marks']:owner['hat_marks'].append(mark)
                    if set(owner['hat_marks'])=={'+','○'} and not any(
                            r.get('xy')==owner['source_xy'] and '열림·닫힘' in r['reason'] for r in bar['review']):
                        _review(bar,'같은 음표의 열림·닫힘 표지를 확인해 주세요',xy=owner['source_xy'])
                        # If + is printed to the right of a centered open sign,
                        # retain the open attack until the score-wide answer.
                        if owner['instrument']=='open_hat' and abs(owner['source_xy'][0]-g['x'])<space*1.35:
                            owner['instrument']='closed_hat'
                            owner['close_hat']=True
    if grace: _review(bar,'연결할 본음이 없는 꾸밈음')
    bar['duration_quarters']=str(cursor)
    bar['duration_valid']=cursor==expected
    if not bar['duration_valid']: _review(bar,'음길이 합이 박자표와 달라요',actual=str(cursor),expected=str(expected))
    if any(s['code']==0xE500 for s in symbols):bar['repeat_previous']=1
    if any(s['code'] in (0xE501,0xE502) for s in symbols):
        bar['repeat_previous']=2 if any(s['code']==0xE501 for s in symbols) else 4
        _review(bar,'여러 마디 반복 범위를 확인해 주세요')
    # Curves at note height may be ties/slurs. Preserve the exact geometry and
    # make the ambiguity visible, rather than removing a possible attack.
    ties=[c for c in page.curves if c['width']>space*.8 and c['height']<space*2 and staff['x0']-space<c['x0']<staff['x1'] and staff['top']-space*3<c['top']<staff['bottom']+space*2
          and any(item[0]=='c' for item in c.get('path',[]))]
    if ties:
        bar['tie_shapes']=[]
        for c in ties:
            shape=dict(rect=[c['x0'],c['top'],c['x1'],c['bottom']])
            points=c.get('pts',[])
            if points:
                shape['ends']=[min(points,key=lambda p:p[0]),max(points,key=lambda p:p[0])]
            bar['tie_shapes'].append(shape)
        _review(bar,'붙임줄/이음줄의 새 타격 여부를 확인해 주세요')
        continuations=[]
        resolved_curves=0
        for curve,shape in zip(ties,bar['tie_shapes']):
            pairs=[]
            for left in bar['hits']:
                for right in bar['hits']:
                    if left is right or left['tick']>=right['tick']:continue
                    same_hat=left['source_head']==right['source_head'] and {left['instrument'],right['instrument']}<={'open_hat','closed_hat'}
                    if left['instrument']!=right['instrument'] and not same_hat:continue
                    lx,ly=left['source_xy'];rx,ry=right['source_xy']
                    if abs(ly-ry)>space*.3:continue
                    if not -space*.5<curve['x0']-lx<space*2:continue
                    if not -space*1.2<curve['x1']-rx<space*1.2:continue
                    if min(abs(curve['top']-ry),abs(curve['bottom']-ry))>space*1.5:continue
                    vertical=min(abs(curve['top']-ry),abs(curve['bottom']-ry))
                    if 'ends' in shape:
                        start,end=shape['ends']
                        if abs(start[1]-ly)>1.5*space or abs(end[1]-ry)>1.5*space:
                            continue
                    pairs.append((abs(curve['x0']-lx-space)+abs(curve['x1']-rx)+2*vertical,left,right))
            if pairs:
                _,left,right=min(pairs,key=lambda p:p[0])
                if getattr(page,'scan_geometry',False) and left['instrument']=='open_hat' and '+' in right.get('hat_marks',[]):
                    right['action']='close_hat'
                if not getattr(page,'musescore4',False):left['tie_start']=True
                if getattr(page,'musescore4',False):
                    previous=[h for h in bar['hits'] if h['source_step']==right['source_step'] and h['tick']<right['tick']]
                    if previous:
                        left=max(previous,key=lambda h:h['tick'])
                        right['tie_from_xy']=left['source_xy']
                if right not in continuations:
                    continuations.append(right)
                    pitches=(left['source_step']==right['source_step'] and left['source_head']==right['source_head'])
                    adjacent=(F(str(left['tick']))/4+F(left['duration_quarters'])==F(str(right['tick']))/4)
                    if pitches and adjacent and len(pairs)==1 and 'ends' in shape:
                        resolved_curves+=1
        if resolved_curves==len(ties) and getattr(page,'retain_notation',False):
            bar['review']=[r for r in bar['review'] if r['reason']!='붙임줄/이음줄의 새 타격 여부를 확인해 주세요']
        if continuations:
            bar['tie_continuations']=[{**h,'new_attack':False} for h in continuations]
            bar['hits']=[h for h in bar['hits'] if h not in continuations]
    bar['repeat_start']=any(s['code']==0xE040 for s in symbols)
    bar['repeat_end']=any(s['code']==0xE041 for s in symbols)
    # Many exporters draw repeat bars as lines + two dots, not a repeat glyph.
    repeat_dots=[s for s in symbols if s['code']==0xE044]
    if repeat_dots:
        bar['repeat_start']=any(s['x']-staff['x0']<width*.15 for s in repeat_dots)
        bar['repeat_end']=any(staff['x1']-s['x']<width*.15 for s in repeat_dots)
    text=re.sub(r'\s+','',bar['text'].lower())
    bar['segno']=any(s['code']==0xE047 for s in symbols)
    bar['coda']=any(s['code']==0xE048 for s in symbols) and 'tocoda' not in text
    bar['to_coda']='tocoda' in text
    bar['fine']='fine' in text
    bar['dal_segno']='d.s.' in text or any(s['code']==0xE045 for s in symbols)
    bar['da_capo']='d.c.' in text or any(s['code']==0xE046 for s in symbols)
    bar['al_coda']='alcoda' in text
    # An ending number belongs to a horizontal bracket with a short vertical
    # hook, never to a bare measure number. Ambiguous brackets stay in review.
    brackets=[l for l in page.lines if l['width']>space*3 and l['height']<.2 and staff['top']-space*10<l['top']<staff['top']-space*2 and l['x0']<staff['x1'] and l['x1']>staff['x0']]
    endings=[]
    for line in brackets:
        if getattr(page,'scan_geometry',False) and not line.get('scan_volta'):
            continue
        hooks=[l for l in page.lines if l['width']<.2 and space*.5<l['height']<space*4 and abs(l['x0']-line['x0'])<1 and abs(l['top']-line['top'])<1]
        if not hooks:continue
        labels=[c['text'] for c in ordinary if c['text'] in ('1','2','3','4') and line['x0']<=c['x0']<line['x0']+space*4 and abs(c['top']-line['top'])<space*3]
        endings.extend(int(t) for t in labels)
    if getattr(page,'musescore4',False):
        label=re.fullmatch(r'\s*([1-4])\.\s*',bar['text'])
        bracket=any(staff['top']-space*10 < c['top'] < c['bottom'] < staff['top']
                    and abs(c['x0']-staff['x0'])<space and c['width']>4*space
                    and space<c['height']<space*4 and [op[0] for op in c.get('path',[])]
                    in (['m','l','l'],['m','l','l','l']) for c in page.curves)
        if label and bracket:
            endings.append(int(label[1]))
        if repeat_dots:
            bar['repeat_start'] |= any(s['x']-staff['x0'] < space*6 and
                s['x'] < (staff['x0']+staff['x1'])/2 for s in repeat_dots)
    if endings:bar['ending']=sorted(set(endings))
    return bar


def _score_mapping(bars):
    """Choose once per document; keep original head/step for review and edits."""
    positions=Counter(h['source_step'] for b in bars for h in b['hits']
                      if h.get('source_head')=='0xe0a9' and h['source_step'] in (-1,0))
    text=' '.join(b['text'] for b in bars).lower()
    has_hat=bool(re.search(r'h[.,]?h[.,]?\b|hi[ -]?hat',text))
    has_ride=bool(re.search(r'\bride\b|r[.,]?\s*cym',text))
    questions=[]
    explicit_hat_top=any(h.get('source_head')=='0xe0a9' and h.get('source_step')==0
                         and (h['instrument']=='open_hat' or h.get('close_hat')) for b in bars for h in b['hits'])
    # Two substantial, separate passages can use different engraving heights
    # for the same timekeeping part. Repeated rhythmic vocabulary supports a
    # hi-hat default, while a short contrasting ride passage stays distinct.
    patterns={-1:Counter(),0:Counter()};mixed=0
    for bar in bars:
        heads=[h for h in bar['hits'] if h.get('source_head')=='0xe0a9' and h.get('source_step') in (-1,0)]
        if {h['source_step'] for h in heads}=={-1,0}:mixed+=1
        for step in (-1,0):
            ticks=tuple(sorted(h['tick'] for h in heads if h['source_step']==step and h.get('tick') is not None))
            if len(ticks)>=4:patterns[step][ticks]+=1
    shared=sum((patterns[-1]&patterns[0]).values())
    lower_hat_controls=sum(any(h.get('source_head')=='0xe0a9' and h['source_step']==-1
                               and (h.get('close_hat') or h.get('hat_marks')) for h in b['hits'])
                           for b in bars if b.get('scan_geometry'))
    separate_hat_register=lower_hat_controls>=2 and not explicit_hat_top
    bell_passages=sum(any(h['instrument']=='ride_bell' and h.get('source_step')==0 for h in b['hits'])
                      and any(h.get('source_head')=='0xe0a9' and h.get('source_step')==0 for h in b['hits'])
                      for b in bars if b.get('scan_geometry'))
    passage_hat=(len(positions)==2 and min(positions.values())>=sum(positions.values())*.25
                 and shared>=4 and mixed<=max(1,len(bars)*.02) and not has_ride and not separate_hat_register)
    if bell_passages>=2 and len(positions)==2:
        top='ride';basis='ride_bell_register'
        questions.append(dict(id='x_top',head='0xe0a9',step=0,choices=['ride','closed_hat'],answer=None,
                              prompt='라이드 벨과 같은 높이에 반복된 ×를 라이드로 연주하나요?'))
    elif explicit_hat_top:top='closed_hat';basis='hi_hat_control'
    elif passage_hat:top='closed_hat';basis='repeated_passage_height'
    elif -1 in positions and 0 in positions:top='ride';basis='two_positions'
    elif has_hat != has_ride:top='closed_hat' if has_hat else 'ride';basis='legend'
    else:
        top='closed_hat';basis='default'
        if positions:
            questions.append(dict(id='x_top',head='0xe0a9',step=next(iter(positions)),
                                  prompt='이 악보의 X 음표(맨 윗줄)는 하이햇인가요, 라이드인가요?',
                                  choices=['closed_hat','ride'],answer=None))
    if passage_hat and not explicit_hat_top:
        questions.append(dict(id='x_top',head='0xe0a9',step=0,
                              prompt='이 악보의 X 음표(맨 윗줄)는 하이햇인가요, 라이드인가요?',
                              choices=['closed_hat','ride'],answer=None,
                              reason='두 높이에서 같은 반주 리듬이 반복돼 하이햇을 기본값으로 골랐어요. 라이드 구절인지 확인해 주세요'))
    elif basis=='hi_hat_control' and len(positions)==2:
        questions.append(dict(id='x_top',head='0xe0a9',step=0,
                              prompt='이 악보의 X 음표(맨 윗줄)는 하이햇인가요, 라이드인가요?',
                              choices=['closed_hat','ride'],answer=None,
                              reason='두 높이를 쓰지만 윗줄 X에도 하이햇 열기/닫기 표시가 있어요'))
    elif basis=='two_positions' and any(
            {h.get('source_step') for h in b['hits'] if h.get('source_head')=='0xe0a9' and h.get('source_step') in (-1,0)}=={0}
            for b in bars):
        # Two X pitches are a convention, not proof of two instruments.
        # Separate passages that switch X height are ambiguous even though
        # simultaneous use in a bar supports two instruments. Keep the
        # automatic reading visible and allow one document-wide answer.
        questions.append(dict(id='x_top',head='0xe0a9',step=0,
                              prompt='이 악보의 X 음표(맨 윗줄)는 하이햇인가요, 라이드인가요?',
                              choices=['closed_hat','ride'],answer=None,
                              reason='두 높이만으로는 악기를 확정할 수 없어요. 현재 자동 판독은 라이드예요'))
    for bar in bars:
        if basis=='two_positions' and not has_ride and questions:
            cymbals=[h for h in bar['hits'] if h['source_head']=='0xe0a9' and h['source_step'] in (-1,0)]
            if cymbals and all(h['source_step']==0 for h in cymbals):
                bar.setdefault('review',[]).append(dict(reason='다른 구절과 높이가 다른 × 머리의 하이햇·라이드 배정을 확인해 주세요'))
        for hit in [*bar['hits'],*bar.get('tie_continuations',[])]:
            if hit.get('source_head')=='0xe0a9' and hit['source_step'] in (-1,0):
                mapped='closed_hat' if len(positions)==2 and hit['source_step']==-1 else top
                hit['instrument']='open_hat' if mapped=='closed_hat' and hit['instrument']=='open_hat' else mapped
    return dict(x_positions=dict(positions),x_top=top,basis=basis,
                shapes={'0xe0b3':'crash','0xe0db':'closed_hat / ride_bell by staff position',
                        '0xe0be':'ride_bell','0xe0bf':'ride_bell'}),questions


def answer_mapping(score, question_id, instrument):
    question=next((q for q in score.get('questions',[]) if q['id']==question_id),None)
    if question is None or instrument not in question['choices']:raise ValueError('악기 질문과 답을 확인해 주세요')
    from .interpretation import apply_answer
    apply_answer(score,question,instrument)


def _cross_bar_ties(bars):
    # Same staff step, adjacent duration, and an incoming curve ending at the
    # first head. A slur between different pitches never suppresses an attack.
    for previous,current in zip(bars,bars[1:]):
        curves=list(current.get('tie_shapes',[]))
        if ('page' in previous and previous['page']==current.get('page')
                and previous['staff_rect'][1]==current['staff_rect'][1]):
            curves.extend(r for r in previous.get('tie_shapes',[]) if r['rect'][2]>current['staff_rect'][0])
        if not curves:
            continue
        space=(current['staff_rect'][3]-current['staff_rect'][1])/4
        n,d=map(int,previous['time_signature'].split('/'))
        ending=[h for h in [*previous['hits'],*previous.get('tie_continuations',[])]
                if F(h.get('nominal_start',F(str(h['tick']))/4))+F(h['duration_quarters'])==F(n*4,d)]
        for curve in curves:
            left,top,right,bottom=curve['rect']
            candidates=[]
            for hit in current['hits']:
                x,y=hit['source_xy']
                dy=min(abs(top-y),abs(bottom-y))
                if hit['tick']!=0 or abs(right-x)>=space*1.2 or left>=x-space or dy>=space*1.5:
                    continue
                for prior in ending:
                    hat=(prior.get('source_head')==hit.get('source_head') and
                         {prior['instrument'],hit['instrument']}=={'open_hat','closed_hat'})
                    if (prior.get('source_step')==hit.get('source_step') and prior.get('voice')==hit.get('voice')
                            and (hat or prior['instrument']==hit['instrument'])):
                        if 'ends' in curve:
                            start,end=curve['ends']
                            px,py=prior['source_xy']
                            same_staff=(previous.get('page')==current.get('page') and
                                        previous['staff_rect'][1]==current['staff_rect'][1])
                            if abs(end[1]-y)>1.5*space:
                                continue
                            if same_staff and not (-.5*space<start[0]-px<2*space and abs(start[1]-py)<1.5*space):
                                continue
                            if not same_staff:
                                _review(current,'오선 경계를 넘는 붙임줄의 시작 머리를 확인해 주세요')
                        candidates.append((2*dy+abs(right-x),prior,hit))
            candidates.sort(key=lambda item:item[0])
            if not candidates:
                if left < current['staff_rect'][0] < right:
                    _review(current,'마디 경계를 넘는 붙임줄의 끝 머리를 확인해 주세요',x=right)
                continue
            distance,prior,hit=candidates[0]
            if len(candidates)>1:
                _review(current,'넘어온 붙임줄의 끝 음표가 여러 개예요',xy=hit['source_xy'])
                continue
            if not current.get('engraved') and not current.get('tie_shapes'):
                _review(current,'앞 마디에서 넘어오는 곡선의 새 타격 여부를 확인해 주세요',xy=hit['source_xy'])
            if current.get('scan_geometry') and prior['instrument']=='open_hat' and '+' in hit.get('hat_marks',[]):
                hit['action']='close_hat'
            prior['tie_start']=True
            ending.remove(prior)
            current.setdefault('tie_continuations',[]).append({**hit,'new_attack':False,'cross_bar':True})
            current['hits'].remove(hit)


def unfold(bars):
    """Bounded repeat interpreter; unresolved navigation remains reviewable."""
    result=[]; start=0; completed=set(); index=0;pass_number=1;jumped=False;coda_armed=False
    segno=next((i for i,b in enumerate(bars) if b.get('segno')),None)
    coda=next((i for i,b in enumerate(bars) if b.get('coda')),None)
    for bar in bars:
        if bar.get('dal_segno') and sum(bool(b.get('segno')) for b in bars) != 1 or (
                bar.get('to_coda') and sum(bool(b.get('coda')) for b in bars) != 1):
            _review(bar,'D.S./D.C./Coda/Fine의 연주 순서를 확인해 주세요')
    if any(b.get('scan_geometry') for b in bars):
        for target, instructions in (('segno', ('dal_segno',)), ('coda', ('to_coda','al_coda'))):
            if not any(b.get(target) for b in bars) or all(any(b.get(k) for b in bars) for k in instructions):
                continue
            for b in bars:
                if b.get(target) and b.get('scan_geometry'):
                    _review(b,'이동 기호와 짝이 되는 D.S. 또는 코다 지시를 확인해 주세요')
    while index<len(bars):
        bar=bars[index]
        if bar.get('repeat_start') and start!=index:start=index;pass_number=1
        play=not bar.get('ending') or pass_number in bar['ending']
        if play:result.append(index)
        if len(result)>max(10000,len(bars)*8):raise UnsupportedPDF('반복 순서가 너무 길어요. 확인이 필요합니다')
        if play and jumped and bar.get('fine'):break
        if play and jumped and coda_armed and bar.get('to_coda'):
            if coda is None:_review(bar,'Coda 위치를 찾지 못했어요')
            else:index=coda;coda_armed=False;continue
        if play and not jumped and (bar.get('da_capo') or bar.get('dal_segno')):
            target=0 if bar.get('da_capo') else segno
            if target is None:_review(bar,'Segno 위치를 찾지 못했어요')
            else:index=target;jumped=True;coda_armed=bar.get('al_coda',False);pass_number=1;continue
        if bar.get('repeat_end') and index not in completed and (not jumped or not coda_armed):
            completed.add(index);index=start;pass_number=2
        else:index+=1
    return result


def read_pdf(path, render_dir=None, *, retain_notation=False, scan_timings=None, progress=None):
    import pdfplumber
    printed_scan=False
    swing=None
    legend={}
    bars=[]; pages=[]; fonts=Counter(); inventory=Counter(); signature='4/4'; bpm=None
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages)>30: raise UnsupportedPDF('PDF는 30쪽까지 올릴 수 있어요')
        creator=str(pdf.metadata.get('Creator',''))
        ms4=bool(re.search(r'MuseScore(?: Studio)? Version:\s*4\.',creator))
        ms4_version=tuple(map(int,re.search(r'Version:\s*(4)\.(\d+)',creator).groups())) if ms4 else None
        for page in pdf.pages:
            if progress:progress(page.page_number,len(pdf.pages))
            if ms4:
                from .engraving import scaled_layout
                scaled_layout(page)
            original_width,original_height=page.width,page.height
            if page.width>8000 or page.height>8000:raise UnsupportedPDF('PDF 쪽 크기가 너무 커요')
            # Phone scans often store one page as a large photo (page size in pixels).
            if not page.chars and page.images:
                from .scan import adapt_page
                page=adapt_page(page,path,printed_layout=printed_scan)
                if not hasattr(page,'scan_geometry'):
                    raise UnsupportedPDF('스캔한 악보에서 오선을 찾지 못했어요')
                printed_scan=page.printed_layout
                if scan_timings is not None:
                    from time import perf_counter
                    geometry_ready = perf_counter()
            elif not page.chars:
                from .outline import recover_page
                page=recover_page(page)
            if ms4:
                from .musescore4 import prepare_page
                page=prepare_page(page)
            page.retain_notation=retain_notation
            staffs=_staffs(page); symbols=page.symbols if hasattr(page,'symbols') else _glyphs(page)
            if retain_notation or ms4:
                from .articulation import hat_paths
                symbols=list(symbols)
                for staff in staffs:
                    symbols.extend(hat_paths(page,staff,symbols))
            if ms4:
                from .engraving import printed_kit
                kit,legend_rows=printed_kit(page,staffs,symbols)
                legend.update(kit)
                staffs=[st for st in staffs if st not in legend_rows]
                if not staffs and legend_rows:
                    pages.append(dict(page=page.page_number,width=original_width,height=original_height,image=f'page-{page.page_number}.png'))
                    continue
                if page.page_number==1 and staffs:
                    from .engraving import swing_equation
                    swing=swing_equation(page,staffs[0]['top'])
                for symbol in symbols:
                    symbol['musescore4']=True;symbol['musescore4_version']=ms4_version
            fonts.update(c['fontname'].split('+')[-1] for c in page.chars)
            inventory.update(hex(s['code']) for s in symbols)
            if not staffs or not any(s['code'] in HEADS|set(RESTS) for s in symbols):
                raise NoNotes('이 PDF는 자동으로 읽을 수 없어요. 음표가 글자가 아니라 그림(선)으로 저장된 PDF예요. 같은 곡 영상을 채보 탭에서 악보로 만들면 연주 점검에서 "앱이 만든 악보"로 고를 수 있어요')
            if bpm is None:
                tempo=[s for s in symbols if s['code']==0xECA5]
                for mark in tempo:
                    chars=[c for c in page.chars if mark['x']<c['x0']<mark['x']+100 and abs(page.height-c['matrix'][5]-mark['y'])<3]
                    match=re.search(r'=\s*(\d+(?:\.\d+)?)',''.join(c['text'] for c in sorted(chars,key=lambda c:c['x0'])))
                    if match:bpm=float(match[1]);break
            positions=Counter()
            for staff in staffs:
                for h in symbols:
                    if h['code']==0xE0A9 and staff['x0']<=h['x']<staff['x1'] and staff['top']-staff['space']*3<h['y']<=staff['top']+staff['space']*.2:
                        positions[round((h['y']-staff['top'])/(staff['space']/2))]+=1
            hat_position=positions.most_common(1)[0][0] if positions else -1
            page_bars=[]
            courtesy = page.courtesy_meters(staffs) if hasattr(page,'courtesy_meters') else {}
            for staff in staffs:
                if ms4:
                    from .musescore4 import read_bar
                    bar=read_bar(page,staff,symbols,hat_position,signature)
                    from .engraving import audit_bar
                    audit_bar(page,staff,bar)
                elif getattr(page,'outline_printer',False) or getattr(page,'scan_geometry',False):
                    from .outline_printer import read_bar
                    bar=read_bar(page,staff,symbols,hat_position,signature)
                else:
                    bar=_read_bar(page,staff,symbols,hat_position,signature,staffs)
                    if retain_notation:
                        if not bar['duration_valid']:
                            from .musescore4 import read_bar
                            split=read_bar(page,staff,symbols,hat_position,signature)
                            if split['duration_valid'] and len(split.get('voice_durations',{}))==2:
                                bar=split
                                notes=[*bar['hits'],*bar.get('tie_continuations',[])]
                                for h in notes:
                                    h['played_start']=h['nominal_start']
                                    h.pop('accent',None)
                        from .engraving import path_usage, assign_parentheses
                        bar['symbol_usage']=[]
                        printed_heads=[*bar['hits'],*bar.get('tie_continuations',[])]
                        widths={(g['x'],g['y']):g['width'] for g in bar['symbols'] if g['code'] in HEADS}
                        assign_parentheses(page,staff,bar,printed_heads,widths,bar['symbol_usage'])
                        path_usage(page,staff,bar)
                        claims=Counter(tuple(h['source_xy']) for h in [*bar['hits'],*bar.get('tie_continuations',[])])
                        claims.update(tuple(g['source_xy']) for h in bar['hits'] for g in h.get('graces',[]))
                        if any(claims[g['x'],g['y']]!=1 for g in bar['symbols'] if g['code'] in HEADS):
                            _review(bar,'소유 음표를 확정할 수 없는 머리가 있어요')
                        lengths=defaultdict(F)
                        for row in bar['rhythm']:
                            lengths[row['voice']]+=F(row['duration'])
                        if len(lengths)>1 and len(set(lengths.values()))>1:
                            _review(bar,'두 성부의 길이가 달라요')
                shapes = {(g['x'], g['y']): g['head_shape'] for g in bar['symbols'] if 'head_shape' in g}
                for hit in [*bar['hits'], *bar.get('tie_continuations', [])]:
                    shape = shapes.get(tuple(hit['source_xy']))
                    if 'hand_xy' in hit:
                        bar.setdefault('hand_directions', []).append(dict(
                            text=hit.pop('sticking'), nominal=hit['nominal_start'],
                            step=hit['source_step'], voice=hit['voice'], xy=hit.pop('hand_xy')))
                    if shape:
                        hit['head_shape'] = shape
                if retain_notation or ms4:
                    from .articulation import assign_articulations
                    assign_articulations(page,staff,bar)
                if hasattr(page,'outline_unknown'):
                    from .outline import review_unknown
                    review_unknown(page,bar)
                if hasattr(page,'finish_bar'):page.finish_bar(bar)
                signature=courtesy.get((staff['top'],staff['x1']),bar['time_signature'])
                if ms4:
                    attacks=[g['x'] for g in bar['symbols'] if g['code'] in HEADS|set(RESTS)]
                    digits=[g for g in bar['symbols'] if 0xE080<=g['code']<=0xE089 and attacks
                            and g['x']>max(attacks) and g['x']>staff['x0']+(staff['x1']-staff['x0'])/2]
                    upper=[g for g in digits if abs(g['y']-staff['top']-staff['space'])<staff['space']*.3]
                    lower=[g for g in digits if abs(g['y']-staff['top']-3*staff['space'])<staff['space']*.3]
                    pairs=[(u,l) for u in upper for l in lower if abs(u['x']-l['x'])<staff['space']*.3]
                    if pairs:
                        u,l=max(pairs,key=lambda pair:pair[0]['x'])
                        if l['code']>0xE080:
                            signature=f"{u['code']-0xE080}/{l['code']-0xE080}"
                page_bars.append(bar)
            if ms4:
                from .musescore4 import directions
                directions(page,staffs,page_bars)
            if page_bars and all('paths' in b for b in page_bars):
                from .engraving import assign_paths
                assign_paths(page_bars)
            from .tempo import assign_tempo_words
            assign_tempo_words(page, staffs, page_bars)
            left_edges = {st['top']: min(s['x0'] for s in staffs if s['top'] == st['top']) for st in staffs}
            for mark in (g for g in symbols if g['code']==0xECA5):
                candidates=[(st,b) for st,b in zip(staffs,page_bars)
                            if 0 < st['top']-mark['y'] < st['space']*12
                            and (st['x0'] <= mark['x'] < st['x1'] or
                                 st['x0'] == left_edges[st['top']] and st['x0']-4*st['space'] <= mark['x'] < st['x0'])]
                if not candidates:continue
                st,b=min(candidates,key=lambda pair:(pair[0]['top']-mark['y'],abs(pair[0]['x0']-mark['x'])))
                chars=sorted((c for c in page.chars if mark['x']<c['x0']<mark['x']+st['space']*13
                              and abs(page.height-c['matrix'][5]-mark['y'])<3),key=lambda c:c['x0'])
                match=re.search(r'=\s*(\d+(?:\.\d+)?)',''.join(c['text'] for c in chars))
                if match and 20<=float(match[1])<=400:
                    b['printed_bpm']=float(match[1])
            for bar in page_bars:
                count=bar.get('multi_measure_rest',1)
                for rest_index in range(count):
                    expanded_bar=deepcopy(bar)
                    if count>1:
                        expanded_bar['multi_rest_index']=rest_index+1
                        if rest_index:
                            # One printed rest has one drawing to inspect.
                            expanded_bar['review'] = [r for r in expanded_bar['review'] if 'shape' not in r]
                    bars.append(expanded_bar)
            pages.append(dict(page=page.page_number,width=original_width,height=original_height,image=f'page-{page.page_number}.png'))
            if scan_timings is not None and getattr(page, 'scan_geometry', False):
                scan_timings.append({**page.diagnostics['stages'], 'interpret': perf_counter()-geometry_ready})
            if ms4:
                from .engraving import glyph_atlas
                pages[-1]['glyph_atlas']=glyph_atlas(page)
    if bpm is None:
        bpm=120.;_review(bars[0],'빠르기를 읽지 못했어요. BPM을 확인해 주세요')
    if not 20<=bpm<=400:raise UnsupportedPDF('읽은 BPM이 허용 범위(20~400)를 벗어났어요')
    if ms4:
        first = bars[0]
        n,d=map(int,first['time_signature'].split('/'))
        lengths=set(first.get('voice_durations',{}).values())
        if len(lengths)==1 and 0 < F(next(iter(lengths))) < F(n*4,d) and len(bars)>1 and bars[1]['duration_valid']:
            first['pickup_quarters']=next(iter(lengths))
        from .musescore4 import apply_mapping
        mapping,questions=apply_mapping(bars)
        from .engraving import assign_controls, kit_questions, performance, review_repeated_ghosts
        assign_controls(bars)
        review_repeated_ghosts(bars)
        questions.extend(kit_questions(bars,legend))
        mapping['printed_kit']=legend
        for bar in bars:
            performance(bar,swing is not None)
        if swing:bars[0]['swing_sixteenths']=swing
    else:
        mapping,questions=_score_mapping(bars)
        if retain_notation:
            from .engraving import kit_questions
            questions.extend(kit_questions(bars,legacy=True))
    _cross_bar_ties(bars)
    state='closed_hat';section_reset=False;silence_reset=False;printer_cymbal='closed_hat';silent_hat_bars=0
    if ms4:
        for i,bar in enumerate(bars):
            span=bar.get('repeat_previous',0)
            if span>1 and i>=span:
                continuation=bars[i+1:i+span]
                if len(continuation)==span-1 and all(not b['rhythm'] and not b.get('repeat_previous') for b in continuation):
                    for blank in continuation:blank['repeat_previous']=span
                    bar['review']=[r for r in bar['review'] if r['reason']!='여러 마디 반복 범위를 확인해 주세요']
    bounded_hat_passage = False
    passage_step = None
    for i,bar in enumerate(bars):
        bar['source_measure']=i+1
        text=bar['text'].lower()
        if bar.get('outline_printer'):
            # Legacy charts use the same top X for hat and ride, with a
            # passage-level word above the staff. Preserve that direction.
            if 'ride' in text:printer_cymbal='ride'
            elif any(label in text for label in ('h.h','h,h','hihat','hi-hat')):printer_cymbal='closed_hat'
            for hit in sorted(bar['hits'],key=lambda h:h['tick']):
                if hit.get('source_head')!='0xe0a9' or hit.get('source_step') not in (-1,0):
                    continue
                if hit.get('hat_marks'):
                    printer_cymbal='closed_hat'
                    hit['instrument']='closed_hat' if '+' in hit['hat_marks'] else 'open_hat'
                elif printer_cymbal=='ride':
                    hit['instrument']='ride'
        if not ms4:
            # Link a printed name only when this is the bar's sole X register.
            crosses = [h for h in bar['hits'] if h['source_head'] == '0xe0a9']
            if crosses and all(h['source_step'] == 1 for h in crosses):
                ride = bool(re.search(r'\bride\b', text))
                hat = bool(re.search(r'\bh[.,]h\b|hi[ -]?hat', text))
                if ride != hat:
                    for h in crosses:
                        h['named_cymbal'] = True
                        h['instrument'] = 'ride' if ride else 'closed_hat'
        directions=sorted(bar.pop('hat_directions',[]))
        if directions:
            # A closed-hat direction centered on a circled cymbal head
            # leaves the first attack ambiguous even if the later Xs are clear.
            space=(bar['staff_rect'][3]-bar['staff_rect'][1])/4
            for x,mode in directions:
                if mode=='closed_hat' and any(h['source_head']=='0xe0b3' and
                        abs(h['source_xy'][0]-x)<space for h in bar['hits']):
                    _review(bar,'닫힘 지시 바로 아래 원 안 ×의 악기를 확인해 주세요',x=x)
        if bounded_hat_passage and state=='open_hat' and i and not directions:
            previous = bars[i-1]['hits']
            previous_hats = [h for h in previous if h['instrument']=='open_hat']
            fill = (len(previous_hats)<=1 and any(h['instrument'].endswith('_tom') for h in previous))
            new_pattern = fill and any(h['tick']==0 and h['instrument']=='crash' for h in bar['hits'])
            section = re.search(r'verse|chorus|intro|bridge|interlude|outro|int\.',text,re.I)
            crosses = [h['source_step'] for h in bar['hits'] if h['source_head']=='0xe0a9']
            changed_register = passage_step is not None and passage_step not in crosses and len(crosses)>=2
            if section or new_pattern or changed_register:
                state='closed_hat'
                bounded_hat_passage=False
                if not section:
                    _review(bar,'반주 패턴이 바뀐 뒤 하이햇 열림 지시의 범위를 확인해 주세요')
        if directions:
            bounded_hat_passage=bool(bar.get('direction_first'))
            passage_step = None
            candidates = [h for h in bar['hits'] if h['source_head']=='0xe0a9' and h['source_step'] in (-1,0)]
            if bounded_hat_passage and candidates:
                passage_step=min(candidates,key=lambda h:(abs(h['source_xy'][0]-directions[0][0]),h['source_step']))['source_step']
        if not ms4 and state=='open_hat' and re.search(r'verse|chorus|intro|bridge|interlude|ending',text,re.I):
            section_reset=True
        if directions:
            section_reset=False
            silence_reset=False
        if directions and (bar.get('boxed_section_direction') or re.search(r'verse|chorus|(?:^|\W)intro|bridge|interlude|ending',text,re.I)):
            # A section heading and its kit direction introduce the section,
            # even when the title pushes the letters past the first attack.
            direction_x,state=directions.pop(0)
            if state=='open_hat':
                for h in bar['hits']:
                    if h['instrument']=='closed_hat' and F(str(h['tick']))%4 and h['source_xy'][0]+1<direction_x and not h.get('hat_marks'):
                        h['before_open_text']=True
        hats=[h['source_xy'][0] for h in bar['hits'] if h['source_head']=='0xe0a9' and h['source_step'] in (-1,0)]
        if hats and directions:
            space=(bar['staff_rect'][3]-bar['staff_rect'][1])/4
            directions=[(min(hats,key=lambda h:abs(h-x)) if min(abs(h-x) for h in hats)<=space*2 else x,name)
                        for x,name in directions]
        if not ms4 and not directions and ('h.h' in text or 'h,h' in text or 'hihat' in text or 'hi-hat' in text):
            if 'open' in text:state='open_hat'
            if 'clos' in text:state='closed_hat'
        close_controls=sorted(s['x'] for s in bar['symbols'] if s['code']==0xE5E5)
        for hit in sorted(bar['hits'],key=lambda h:(h['tick'],h['source_xy'][0])):
            while directions and directions[0][0]<=hit['source_xy'][0]+1:
                _,state=directions.pop(0)
            while close_controls and close_controls[0]<=hit['source_xy'][0]+3.5:
                state='closed_hat';silence_reset=False;close_controls.pop(0)
            if hit.pop('close_hat',False):state='closed_hat';silence_reset=False
            if (not ms4 and state=='open_hat' and hit['instrument']=='ride' and hit['source_head']=='0xe0a9'
                    and hit['source_step'] in (-1,0) and (not bounded_hat_passage or passage_step in (None,hit['source_step']))
                    and not (bar.get('scan_geometry') and mapping['basis'] in ('two_positions','ride_bell_register'))):
                hit['instrument']='open_hat'
            if silence_reset and hit['instrument']=='closed_hat' and not hit.get('hat_marks'):
                hit['silence_scope']=True
            if not ms4 and section_reset and state=='open_hat' and hit['instrument']=='closed_hat' and not hit.get('hat_marks'):
                hit['section_scope']=True
            if bounded_hat_passage and state=='open_hat' and (hit['source_head']!='0xe0a9' or
                    (passage_step is not None and hit['source_step']!=passage_step)):
                continue
            if hit['instrument']=='closed_hat':hit['instrument']=state
        if directions:state=directions[-1][1]
        if close_controls:state='closed_hat'
        count=bar.get('repeat_previous',0)
        silent_hat_bars=(silent_hat_bars+1 if not count and 'open' not in text and bar['duration_valid']
                         and all(h['instrument']=='kick' for h in bar['hits']) else 0)
        if not ms4 and silent_hat_bars>=2 and state=='open_hat':
            silence_reset=True
            state='closed_hat'
        if count and i>=count:
            if ms4 or retain_notation:
                for field in ('rhythm','tie_continuations','voice_durations','hand_directions'):
                    if field in bars[i-count]:bar[field]=deepcopy(bars[i-count][field])
                    else:bar.pop(field,None)
            bar['hits']=deepcopy(bars[i-count]['hits']);bar['duration_valid']=bars[i-count]['duration_valid'];bar['duration_quarters']=bars[i-count]['duration_quarters']
            bar['review']=[r for r in bar['review'] if r['reason']!='음길이 합이 박자표와 달라요']
    from .tempo import practice_tempi
    practice_tempi(bars, bpm)
    if any(b.get('printed_bpm',bpm)!=bpm for b in bars):
        current=bpm
        for b in bars:
            current=b.pop('printed_bpm',current)
            b['bpm']=current
    else:
        for b in bars:b.pop('printed_bpm',None)
    for b in bars:
        if not b['duration_valid'] and not b['review']:
            _review(b,'음길이 합이 박자표와 달라요')
    from .interpretation import prepare_questions
    prepare_questions(bars,questions,mapping,ms4)
    if retain_notation:
        from .engraving import review_neighboring_patterns
        review_neighboring_patterns(bars)
    order=unfold(bars);expanded=[]
    for n,index in enumerate(order):
        bar=deepcopy(bars[index]);bar['number']=n+1;expanded.append(bar)
    score=dict(schema_version=1,bpm=bpm,time_signature=expanded[0]['time_signature'],bars=expanded,pages=pages,
               written_measure_count=len(bars),unfolded_order=[x+1 for x in order],creator=creator,
               fonts=dict(fonts),glyph_inventory=dict(inventory),mapping=mapping,questions=questions,
               method='SMuFL origins + staff/stem/beam geometry; no OCR or reference input')
    if any(b.get('scan_geometry') for b in bars):
        score['method']='scan: OFL glyph templates and staff geometry'
    if any(name.startswith('Outline-') for name in fonts):
        score['method']='normalised vector contours + OFL glyph dictionary + staff/stem/beam geometry; no OCR or reference input'
    if render_dir:
        import pypdfium2
        render_dir.mkdir(parents=True,exist_ok=True)
        with pypdfium2.PdfDocument(path) as pdf:
            for index in range(len(pdf)):
                page=pdf[index];bitmap=page.render(scale=1.5)
                bitmap.to_pil().save(render_dir/f'page-{index+1}.png')
                bitmap.close();page.close()
    return score


SCAN_REASON='스캔한 악보는 틀릴 수 있으니 확인해 주세요'


def shown_reviews(bar,known):
    """The reviews the screen asks about; whole-score questions and the general scan note are not among them."""
    return [r for r in bar['review'] if not (bar.get('scan_geometry') and r.get('reason')==SCAN_REASON)
            and (not r.get('question') or r['question'] not in known)]


def bar_ticks(bar):
    if 'pickup_quarters' in bar:
        return float(F(bar['pickup_quarters'])*4)
    n,d=map(int,bar['time_signature'].split('/'))
    return n*16/d


def practice_notation(score):
    """The bars and tempi the practice code places those events in."""
    from .tempo import practice_bpm
    notation=dict(bpm=score['bpm'],time_signature=score['time_signature'],measure_count=len(score['bars']),grid=16)
    if any('bpm' in b or 'pickup_quarters' in b or b['time_signature']!=score['time_signature'] for b in score['bars']):
        notation['bars']=[dict(ticks=bar_ticks(b),bpm=practice_bpm(b,score['bpm'])) for b in score['bars']]
    return notation


def events(score):
    """Same absolute grid + half-tick/flam fields as transcription notation."""
    from .tempo import practice_bpm
    result=[]; offset=0; seconds=0
    for bar in score['bars']:
        for hit in bar['hits']:
            position=offset+float(F(hit['played_start'])*4) if 'played_start' in hit else offset+hit['tick']
            base=int(position)
            event={k:v for k,v in hit.items() if k not in ('tick','source_xy','source_head','source_step')}
            event.update(grid_tick=base,subtick=(position-base)*2,onset=seconds+(position-offset)*15/practice_bpm(bar,score['bpm']),velocity=80)
            result.append(event)
        length=bar_ticks(bar)
        seconds+=length*15/practice_bpm(bar,score['bpm'])
        offset+=length
    return result
