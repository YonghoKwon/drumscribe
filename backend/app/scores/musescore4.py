"""MuseScore 4 vector engraving, isolated from the legacy/outline readers.

Only geometric rules and SMuFL semantics, never score names or reference data.
Staff steps follow MuseScore's default drumset (top line is zero).
"""
from collections import defaultdict
from fractions import Fraction as F
import re


# Resolve the default kit's GM numbers with the application's GM_PITCH map.
# MuseScore 4.1 and 4.6 do not have the same default drumset: e.g. GM47
# moved from step 1 to 2, and GM48 from 0 to 1. Keep that evidence explicit.
DEFAULT_41={0:50,1:47,2:45,3:38,5:41,7:36}
DEFAULT_46={0:50,1:48,2:47,3:38,4:45,5:43,6:41,7:36,8:35}


def bracket_tuplets(page, staff, groups, fits_tuplet=None):
    """Number plus hooked bracket, including split brackets and lower voices."""
    s=staff['space'];result=[]
    for c in page.chars:
        if c['text'] not in ('3','5','6','7'):continue
        cx=(c['x0']+c['x1'])/2;cy=page.height-c['matrix'][5]
        if not staff['x0']<cx<staff['x1'] or not staff['top']-s*8<cy<staff['bottom']+s*8:continue
        horizontals=[l for l in page.lines if l['width']>s and l['height']<.2
                     and abs(l['top']-cy)<s*2.5 and staff['x0']<=l['x0']<l['x1']<=staff['x1']]
        for line in horizontals:
            nearby=[l for l in horizontals if abs(l['top']-line['top'])<.2
                    and min(abs(l['x0']-line['x1']),abs(l['x1']-line['x0']))<s*3]
            left=min(l['x0'] for l in [line,*nearby]);right=max(l['x1'] for l in [line,*nearby])
            if not left<=cx<=right:continue
            hooks=[l for l in page.lines if l['width']<.2 and s*.3<l['height']<s*2
                   and min(abs(l['x0']-left),abs(l['x0']-right))<s*.2
                   and min(abs(l['top']-line['top']),abs(l['bottom']-line['top']))<s*.2]
            if not hooks:continue
            members=[g for g in groups if left-s*1.5<=g['x']<=right+s*.1]
            count=int(c['text'])
            if (fits_tuplet(members,count) if fits_tuplet else len(members)==count):
                item=(members[0]['x']-.1,members[-1]['x']+.1,F(2 if count==3 else 4,count),count)
                if fits_tuplet is None:item=item[:3]
                if item not in result:result.append(item)
    return result


def instrument(h, staff):
    step=round((h['y']-staff['top'])/(staff['space']/2));code=h['code']
    modern=tuple(h.get('musescore4_version',(4,6)))>=(4,6)
    if code==0xE0A9:
        if step>=9:return 'pedal_hat'
        if step==3:return 'side_stick'
        if step==-4:return 'splash'
        if step==-3:return 'crash' if modern else 'china'
        if step==-2:return 'crash'
        if step==1 and not modern:return 'open_hat'
        return 'closed_hat' if step==-1 else 'ride'
    if code==0xE0CF and step==3:return 'snare'
    if code==0xE0B3:return 'open_hat' if step==-1 else 'crash'
    if code in (0xE0BE,0xE0BF):return 'ride_bell'
    if code==0xE0DB:return 'ride_bell' if step<=0 else None
    from backend.app.notation.instruments import GM_PITCH
    return GM_PITCH.get((DEFAULT_46 if modern else DEFAULT_41).get(step))


def prepare_page(page):
    """Split compound straight beam contours; keep curved ties untouched."""
    from copy import copy
    result=copy(page);result.musescore4=True
    curves=[]
    for shape in page.curves:
        if any(p[0]=='c' for p in shape.get('path',[])):
            curves.append(shape);continue
        contours=[];points=[]
        for op,*ps in shape.get('path',[]):
            if op=='m':
                if points:contours.append(points)
                points=list(ps)
            elif op=='l':points.extend(ps)
            elif op=='h':
                if points:contours.append(points);points=[]
        if points:contours.append(points)
        if len(contours)<2:
            curves.append(shape);continue
        for pts in contours:
            xs=[p[0] for p in pts];ys=[p[1] for p in pts]
            curves.append({**shape,'pts':pts,'x0':min(xs),'x1':max(xs),'top':min(ys),'bottom':max(ys),
                           'width':max(xs)-min(xs),'height':max(ys)-min(ys)})
    result._objects={**page.objects,'curve':curves}
    return result


def signature_symbols(symbols, staff):
    """Only paired staff-row digits at the left are active meter, not counts/courtesies."""
    from .importer import HEADS, RESTS
    s=staff['space'];digits=[g for g in symbols if 0xE080<=g['code']<=0xE089
        and staff['x0']<=g['x']<staff['x0']+s*12
        and min(abs(g['y']-staff['top']-s),abs(g['y']-staff['top']-3*s))<s*.3]
    paired=[g for g in digits if any(abs(g['x']-o['x'])<s*.2 and abs(abs(g['y']-o['y'])-2*s)<s*.3 for o in digits)]
    # A courtesy signature can share a short bar with its active signature.
    attacks = [g['x'] for g in symbols if g['code'] in HEADS | set(RESTS)
               and staff['x0'] <= g['x'] < staff['x1']
               and staff['top']-3*s <= g['y'] <= staff['bottom']+3*s]
    if attacks:
        paired = [g for g in paired if g['x'] < min(attacks)]
    return [g for g in symbols if not 0xE080<=g['code']<=0xE089 or g in paired]


def multirest(page, staff, symbols):
    """A thick H rest with two end caps and a centered count above the staff."""
    s=staff['space'];middle=staff['top']+s*2
    for beam in page.lines:
        if not (beam['width']>s*5 and beam['height']<.2 and abs(beam['top']-middle)<s*.2
                and staff['x0']<=beam['x0']<beam['x1']<=staff['x1']):continue
        caps=[l for l in page.lines if l['width']<.2 and s*.7<l['height']<s*2.2
              and abs((l['top']+l['bottom'])/2-middle)<s*.2
              and min(abs(l['x0']-beam['x0']),abs(l['x0']-beam['x1']))<s*.3]
        if len(caps)<2:continue
        digits=sorted([g for g in symbols if 0xE080<=g['code']<=0xE089 and beam['x0']<g['x']<beam['x1']
            and staff['top']-s*4<g['y']<staff['top']-s*.3],key=lambda g:g['x'])
        if digits:
            count=int(''.join(str(g['code']-0xE080) for g in digits))
            if 1<count<=128:return count
    return None


def read_bar(page, staff, symbols, hat_position, signature):
    """Independent up/down stem voices; every present voice must fill the bar."""
    from .importer import _read_bar, _stems, _head_duration, HEADS, RESTS, FLAGS
    s=staff['space'];stems=_stems(page,staff);filtered=signature_symbols(symbols,staff)
    count=multirest(page,staff,symbols)
    if count:
        bar=_read_bar(page,staff,[g for g in filtered if g['code'] not in HEADS|set(RESTS)],hat_position,signature)
        n,d=map(int,bar['time_signature'].split('/'));duration=F(n*4,d)
        bar.update(multi_measure_rest=count,duration_valid=True,duration_quarters=str(duration),review=[],
                   rhythm=[dict(x=(staff['x0']+staff['x1'])/2,position='0',duration=str(duration),beams=0,heads=0,voice=1)])
        return bar
    local=[g for g in filtered if staff['x0']-.1<=g['x']<staff['x1']-.1
           and staff['top']-s*3<=g['y']<=staff['bottom']+s*3]
    notes={0:[],1:[]};flags={0:[],1:[]}
    for g in local:
        if g['code'] in HEADS:
            stem=_head_duration(page,[g],filtered,stems,s)[2]
            voice=int(stem is not None and abs(stem['top']-g['y'])<abs(stem['bottom']-g['y']))
            if stem and g['size']<s*3.3 and stem['top']+s<g['y']<stem['bottom']-s:
                voice=int(abs(stem['x0']-g['x'])<abs(stem['x0']-g['x']-g['width']))
            notes[voice].append(g)
        elif g['code'] in RESTS:
            # MuseScore shifts lower-voice rests down and upper-voice rests up.
            notes[int(g['y']>staff['top']+s*2.5)].append(g)
    for g in filtered:
        if g['code'] in FLAGS:flags[g['code']%2].append(g)
    controls=[g for g in filtered if g['code'] not in HEADS|set(RESTS)|set(FLAGS)]
    voices=[]
    for v,group in notes.items():
        if not group:continue
        b=_read_bar(page,staff,[*controls,*flags[v],*group],hat_position,signature)
        for h in [*b['hits'],*b.get('tie_continuations',[])]:h['voice']=v+1
        for r in b['rhythm']:r['voice']=v+1
        voices.append((v+1,b))
    if not voices:return _read_bar(page,staff,filtered,hat_position,signature)
    align_voices(voices,s)
    bar=voices[0][1]
    bar['voice_durations']={str(v):b['duration_quarters'] for v,b in voices}
    bar['duration_valid']=all(b['duration_valid'] for _,b in voices)
    bar['duration_quarters']=str(max(F(b['duration_quarters']) for _,b in voices))
    hits=[h for _,b in voices for h in b['hits']];rhythm=[r for _,b in voices for r in b['rhythm']]
    review=[]
    for v,b in voices:
        for r in b['review']:
            item={**r,'voice':v} if r['reason']=='음길이 합이 박자표와 달라요' else r
            if item not in review:review.append(item)
    continuations=[h for _,b in voices for h in b.get('tie_continuations',[])]
    bar.update(hits=sorted(hits,key=lambda h:(h['tick'],h['voice'],h['source_xy'][0])),
               rhythm=sorted(rhythm,key=lambda r:(F(r['position']),r['voice'])),review=review,
               symbols=[g for g in symbols if staff['x0']-.1<=g['x']<staff['x1']-.1 and staff['top']-s*10<g['y']<staff['bottom']+s*6])
    if continuations:bar['tie_continuations']=continuations
    return bar


def align_voices(voices, space):
    """Place sparse voices on shared engraving columns, retaining implicit rests.

    A complete independently read voice supplies the time axis. Each sparse
    note/rest must have a matching column, and its printed duration must fit
    before the next attack/end. No stretching or truncating printed durations.
    """
    complete=[b for _,b in voices if b['duration_valid']]
    if not complete:return
    anchors=complete[0]['rhythm'];n,d=map(int,complete[0]['time_signature'].split('/'));expected=F(n*4,d)
    for _,b in voices:
        if b in complete:continue
        positioned=[];previous_end=F(0)
        for r in b['rhythm']:
            matches=[a for a in anchors if abs(a['x']-r['x'])<space*.35]
            if matches:start=F(min(matches,key=lambda a:abs(a['x']-r['x']))['position'])
            else:
                left=[F(a['position']) for a in anchors if a['x']<r['x']]
                right=[F(a['position']) for a in anchors if a['x']>r['x']]
                # A sparse subdivision absent from the other voice is known
                # from its preceding printed duration, bounded by both columns.
                if not left or not right or not max(left)<previous_end<min(right):break
                start=previous_end
            positioned.append((r,start));previous_end=start+F(r['duration'])
        else:
            if not positioned:continue
            gaps=[];end=F(0);valid=True
            for r,start in positioned:
                if start<end or start+F(r['duration'])>expected:valid=False;break
                if start>end:gaps.append(dict(position=str(end),duration=str(start-end),implicit=True,heads=0,beams=0,voice=r['voice'],x=r['x']))
                end=start+F(r['duration'])
            if not valid:continue
            if end<expected:gaps.append(dict(position=str(end),duration=str(expected-end),implicit=True,heads=0,beams=0,voice=positioned[-1][0]['voice'],x=positioned[-1][0]['x']))
            for r,start in positioned:
                for h in [*b['hits'],*b.get('tie_continuations',[])]:
                    if h.get('group_x',h['source_xy'][0])==r['x']:
                        h['nominal_start']=str(start)
                        h['tick']=float(start*4)
                        if h['tick'].is_integer():h['tick']=int(h['tick'])
                r['position']=str(start)
            b['printed_duration_quarters']=b['duration_quarters']
            b['implicit_rests']=gaps;b['rhythm'].extend(gaps)
            b['duration_quarters']=str(expected);b['duration_valid']=True
            b['review']=[r for r in b['review'] if r['reason']!='음길이 합이 박자표와 달라요']


def directions(page, staffs, bars):
    """Assign text to the next staff and retain exact horizontal scope evidence."""
    rows=defaultdict(list)
    for c in page.chars:
        if not any(0xE000<=ord(t)<=0xF8FF for t in c['text']):rows[round(c['top'],0)].append(c)
    for chars in rows.values():
        chars.sort(key=lambda c:c['x0']);text=''.join(c['text'] for c in chars)
        navigation=re.search(r'(?:D\.[SC]\.\s*(?:al\s*(?:Coda|Fine))?|To\s+Coda|Fine)',text,re.I)
        if navigation:
            x=chars[navigation.start()]['x0'];y=chars[navigation.start()]['top']
            candidates=[(st,b) for st,b in zip(staffs,bars)
                        if st['top']-st['space']*10 < y < st['bottom']+st['space']*10
                        and st['x0']<=x<st['x1'] and (not navigation.group().lower().startswith('to') or y < st['top'])]
            if candidates:
                _,b=min(candidates,key=lambda pair:min(abs(pair[0]['bottom']-y), abs(pair[0]['top']-chars[navigation.start()]['bottom'])))
                nav=re.sub(r'\s+','',navigation.group().lower())
                if nav.startswith('d.s.'):b['dal_segno']=True
                if nav.startswith('d.c.'):b['da_capo']=True
                if nav.startswith('tocoda'):b['to_coda']=True
                if nav.startswith('fine'):b['fine']=True
                if 'alcoda' in nav:b['al_coda']=True
                b.setdefault('navigation_text',[]).append(navigation.group())
        section=re.search(r'(?:pre[- ]?)?chorus|verse\s*\d*|intro|bridge|outro|interlude|int\.',text,re.I)
        if section:
            x=chars[section.start()]['x0'];y=max(c['bottom'] for c in chars[section.start():section.end()])
            candidates=[(st,b) for st,b in zip(staffs,bars) if st['top']-st['space']*12<y<st['top']
                        and st['x0']-st['space']*12<x<st['x1']]
            if candidates:
                _,b=min(candidates,key=lambda pair:pair[0]['top']-y)
                b['section']=section.group()
        matches=list(re.finditer(r'(?:(open|closed)\s+(?:hi[ -]?hat|h\.h\.?)|ride)',text,re.I))
        for match in matches:
            before=text[:match.start()];after=text[match.end():]
            x=chars[match.start()]['x0'];y=max(c['bottom'] for c in chars[match.start():match.end()])
            candidates=[(st,b) for st,b in zip(staffs,bars) if st['top']-st['space']*12<y<st['top']
                        and st['x0']-st['space']*4<x<st['x1']]
            if not candidates:continue
            st,b=min(candidates,key=lambda pair:pair[0]['top']-y)
            kind='ride' if match.group().lower()=='ride' else 'open_hat' if match.group(1).lower()=='open' else 'closed_hat'
            # A trailing arrow is an explicit passage direction. A leading
            # arrow before Open Hi-Hat also starts a passage, bounded by the
            # next section heading (not the entire remaining document).
            arrow='->' in before[-5:] or '->' in after[:5] or '→' in before[-3:]+after[:3]
            if '->' in before[-5:]:x=chars[before.rfind('->')]['x0']
            b.setdefault('cymbal_directions',[]).append(dict(instrument=kind,x=x,y=y,persistent=arrow,text=match.group()))
    from .importer import _glyphs
    for g in _glyphs(page):
        if g['code'] not in (0xE047,0xE048):continue
        candidates=[(st,b) for st,b in zip(staffs,bars) if st['top']-st['space']*8<g['y']<st['top']
                    and st['x0']-st['space']*4<g['x']<st['x1']]
        if candidates:
            _,b=min(candidates,key=lambda pair:pair[0]['top']-g['y'])
            if g['code']==0xE047:
                following = [(st, bar) for st, bar in zip(staffs,bars)
                             if abs(st['top']-b['staff_rect'][1]) < .2
                             and 0 < st['x0']-g['x'] < st['space']*1.5]
                if following:
                    b.pop('segno', None)
                    b=following[0][1]
            b['segno' if g['code']==0xE047 else 'coda']=True


def apply_mapping(bars):
    """Default drumset plus positioned, bounded passage/one-note directions."""
    state=None
    uncertain_section=False
    passage_step=None
    ending_entry=None
    for bar in bars:
        if bar.get('ending')==[1] and ending_entry is None:
            ending_entry=(state,uncertain_section,passage_step)
        elif bar.get('ending')==[2] and ending_entry is not None:
            state,uncertain_section,passage_step=ending_entry
            ending_entry=None
        elif not bar.get('ending'):
            ending_entry=None
        # A named musical section terminates an open-hat passage. A later
        # explicit direction on that same bar can start it again.
        # An interlude without a renewed marking leaves its playback intent uncertain.
        if bar.get('section'):
            uncertain_section=state=='open_hat' and bar['section'].lower() in ('int.','interlude')
            state=None
            passage_step=None
        hits=sorted([*bar['hits'],*bar.get('tie_continuations',[])],key=lambda h:(h['source_xy'][0],h['voice']))
        controls=sorted((g for g in bar['symbols'] if g['code'] in (0xE5E5,0xE5E7)),key=lambda g:g['x'])
        if controls and 'staff_rect' in bar:
            top,bottom=bar['staff_rect'][1::2]
            space=(bottom-top)/4
            controls=[g for g in controls if top-space*8<g['y']<top+space*1.5]
        ds=sorted(bar.get('cymbal_directions',[]),key=lambda d:d['x'])
        local={}
        for d in list(ds):
            if not d['persistent']:
                eligible=[h for h in hits if h['instrument'] in ('closed_hat','open_hat','ride')]
                if eligible:
                    nearest=min(eligible,key=lambda h:abs(h['source_xy'][0]-d['x']))
                    local[id(nearest)]=d['instrument']
                ds.remove(d)
        for h in hits:
            if h['instrument']=='china' and h.get('source_head')=='0xe0a9':
                bar['review'].append(dict(reason='높은 × 머리의 차이나·크래시 배정을 확인해 주세요',xy=h['source_xy']))
            if h['instrument']=='crash':
                marks=[g for g in controls if abs(g['x']-h['source_xy'][0])<3.5]
                if marks and not any(other['instrument'] in ('closed_hat','open_hat','ride') and
                                     other['group_x']==h['group_x'] for other in hits):
                    h['hat_marks']=['+' if g['code']==0xe5e5 else '○' for g in marks]
                    h['hat_mark_xy']=[[g['x'],g['y']] for g in marks]
            if h['instrument'] not in ('closed_hat','open_hat','ride'):continue
            x=h['source_xy'][0]
            while ds and ds[0]['x']<=x+3.5:
                d=ds.pop(0)
                if d['persistent']:
                    state=d['instrument']
                    passage_step=h.get('source_step')
                    uncertain_section=False
            if state and h.get('source_head')!='0xe0b3' and (passage_step is None or passage_step==h.get('source_step')):
                h['instrument']=state
            if id(h) in local:h['instrument']=local[id(h)]
            column=[other for other in hits if other['voice']==h['voice'] and
                    other.get('group_x',other['source_xy'][0])==h.get('group_x',x)] if controls else []
            hat=next((other for other in column if other.get('source_step')==-1),None)
            near=[g for g in controls if abs(g['x']-x)<3.5]
            if hat is not None and any(other.get('source_step')==0 for other in column):
                near=([g for g in controls if any(abs(g['x']-other['source_xy'][0])<3.5 for other in column)]
                      if h is hat else [])
            if near:
                h['hat_mark_xy']=[[g['x'],g['y']] for g in near]
                h['hat_marks']=['+' if g['code']==0xE5E5 else '○' for g in near]
                if len(set(h['hat_marks']))>1 and max(g['x'] for g in near)-min(g['x'] for g in near) > (bar['staff_rect'][3]-bar['staff_rect'][1])/8:
                    bar['review'].append(dict(reason='동시에 인쇄된 ○와 +의 연주법을 확인해 주세요',x=x))
                h['instrument']='closed_hat' if any(g['code']==0xE5E5 for g in near) else 'open_hat'
            h.pop('close_hat',None)
        by_xy={tuple(h['source_xy']):h for h in hits}
        for h in list(bar.get('tie_continuations',[])):
            left=by_xy.get(tuple(h.get('tie_from_xy',[])))
            hat_closure=left and left['instrument']=='open_hat' and '+' in h.get('hat_marks',[])
            if hat_closure:h['action']='close_hat'
            if left and (left['instrument']==h['instrument'] or hat_closure):
                left['tie_start']=True
            elif left:
                bar['tie_continuations'].remove(h)
                h.pop('new_attack',None)
                bar['hits'].append(h)
        if bar.get('engraved'):
            rows=[r for r in bar['rhythm'] if not r.get('implicit')]
            for r in rows:
                if any(other['voice']!=r['voice'] and abs(other['x']-r['x'])<.5 and
                       other['position']!=r['position'] for other in rows):
                    bar['review'].append(dict(reason='같은 열의 두 성부에서 시작 박이 달라요',x=r['x']))
                    break
            if (uncertain_section and bar.get('section')) or (state=='open_hat' and any('tom' in h['instrument'] for h in hits)
                                     and any(h['instrument']=='open_hat' for h in hits)):
                bar['review'].append(dict(reason='단락·필인에서 이전 하이햇 지시가 계속되는지 확인해 주세요'))
            from .engraving import audit_controls
            audit_controls(bar)
        # A completed descending tom run replaces the timekeeping voice.
        if state=='open_hat' and hits:
            last=max((F(h.get('nominal_start','0')) for h in hits if h['instrument']=='open_hat'),default=F(-1))
            tail=[h for h in hits if F(h.get('nominal_start','0'))>last]
            tom_steps={h.get('source_step') for h in tail if 'tom' in h['instrument']}
            if len(tom_steps)>=3 or (last<0 and (any(h['instrument']=='ride' for h in tail)
                                                 or all(h['instrument']=='kick' for h in tail))):
                state=None
                passage_step=None
        # Text may start before the next measure's first timekeeping hit.
        for d in ds:
            if d['persistent']:
                state=d['instrument']
                passage_step=None
                uncertain_section=False
    version=next((g['musescore4_version'] for b in bars for g in b['symbols'] if 'musescore4_version' in g),(4,6))
    return dict(basis='MuseScore 4 default drumset + positioned cymbal directions',x_top='ride',
                default_drumset_version=list(version),normal_step_gm=DEFAULT_46 if tuple(version)>=(4,6) else DEFAULT_41),[]
