"""Geometry for photographed engraved charts with long H-shaped silent systems.

This path is selected from ink geometry, never a title, reference or filename.
The ordinary MuseScore raster adapter remains available for its existing layout.
"""
import cv2
import numpy as np


def has_long_rest(binary, systems):
    for staff in systems:
        g=staff['space']; y=round((staff['top']+staff['bottom'])/2)
        roi=binary[round(y-g*.45):round(y+g*.45),int(staff['x0']):int(staff['x1'])]
        if roi.size and np.max(np.sum(roi>0,axis=1))>g*30:
            # A full-width middle staff line is thin; the H-rest has a thick
            # central band, separated from the two neighbouring staff lines.
            thick=np.sum(roi>0,axis=1)>roi.shape[1]*.65
            if np.count_nonzero(thick)>g*.28:
                # A blurred staff line is thick too. The H-rest band ends
                # inside the staff, with a vertical cap crossing each end.
                thickness=(roi>0).sum(axis=0)
                band=np.flatnonzero(thickness>max(g*.30,np.percentile(thickness,3)+g*.10))
                runs=np.split(band,np.flatnonzero(np.diff(band)>1)+1)
                for run in runs:
                    if len(run)<roi.shape[1]*.60 or run[0]<g or run[-1]>roi.shape[1]-g*.5:continue
                    caps=[]
                    for end in (run[0],run[-1]):
                        x=int(staff['x0'])+end
                        patch=binary[round(y-g*.7):round(y+g*.7)+1,round(x-g*.35):round(x+g*.35)+1]
                        caps.append(patch.size and np.max(np.sum(patch>0,axis=0))>g*.80)
                    if all(caps):return True
    return False


def flatten(binary, systems):
    """Track all five long staff lines; remove local slope and paper curvature."""
    height,width=binary.shape
    tracks=[]
    for staff in systems:
        g=staff['space']; offsets=[]
        lo=max(0,round(staff['top']-2*g));hi=min(height,round(staff['bottom']+2*g))
        # Only near-horizontal normals can describe these long staff lines.
        peaks = cv2.HoughLines(binary[lo:hi], 1, np.pi/7200, round(width*.23),
                               min_theta=np.pi/2-.035, max_theta=np.pi/2+.035)
        slope = float(np.median(np.tan(peaks[:5, 0, 1]-np.pi/2))) if peaks is not None else 0.
        # Remove the local affine slope first so each narrow tracking window
        # continues to follow the same staff line at the far side of the page.
        affine=slope*(np.arange(width)-width/2)
        yy,xx=np.indices((hi-lo,width),dtype=np.float32)
        local=cv2.remap(binary,np.float32(xx),np.float32(yy+lo+affine[None,:]),cv2.INTER_NEAREST,borderValue=0)
        local_horizontal=cv2.morphologyEx(local,cv2.MORPH_OPEN,np.ones((1,41),np.uint8))
        # Coarse five-line correlation keeps a curved system edge in view
        # when it drifts by more than half a space from the central baseline.
        shifts=np.arange(-round(g*1.4),round(g*1.4)+1)
        evidence=cv2.blur(np.float32(local_horizontal>0),(max(5,round(2*g)),3))
        scores=sum(evidence[np.clip(round(row)-lo+shifts,0,hi-lo-1)]
                   for row in staff['rows'])
        coarse=shifts[np.argmax(scores-abs(shifts[:,None])/g*.15,axis=0)]
        for row in staff['rows']:
            a,b=max(lo,round(row-1.9*g)),min(hi,round(row+1.9*g)+1)
            ink=np.float32(local_horizontal[a-lo:b-lo]>0)
            ink *= abs(np.arange(a,b)[:,None]-row-coarse[None,:])<=g*.46
            weights=ink.sum(axis=0)
            yy=np.arange(a,b,dtype=np.float32)[:,None]
            valid=weights>0
            if not np.any(valid):continue
            centres=(ink*yy).sum(axis=0)/np.maximum(weights,1)
            centre=np.interp(np.arange(width),np.flatnonzero(valid),centres[valid])
            centre=cv2.GaussianBlur(centre[None,:],(101,1),0)[0]
            offsets.append(centre-row+affine)
        tracks.append(np.median(offsets,axis=0) if offsets else np.zeros(width))
    ys=np.array([(s['top']+s['bottom'])/2 for s in systems])
    grid_y,grid_x=np.indices(binary.shape,dtype=np.float32)
    displacement=np.empty_like(grid_y)
    for x in range(width):displacement[:,x]=np.interp(np.arange(height),ys,[t[x] for t in tracks])
    result=cv2.remap(binary,grid_x,grid_y+displacement,cv2.INTER_NEAREST,borderValue=0)
    return result,displacement


def clean_symbols(symbols,lines,systems):
    from .importer import HEADS,RESTS,FLAGS
    result=[]
    for symbol in symbols:
        staff=min(systems,key=lambda s:abs(s['top']/3-symbol['y']))
        g=staff['space']/3;top=staff['top']/3
        step=round((symbol['y']-top)*2/g)
        code=symbol['code']
        if code in HEADS:
            if symbol.get('scan_detector')!='masked-template':
                if code not in (0xE0A4,0xE0A9,0xE0B3):continue
                if not 3.3*g<symbol['size']<4.7*g:continue
                if symbol.get('scan_error',1)>.24:continue
            # Percussion clefs occupy the first two spaces. Their two upright
            # strokes are not a cymbal, slash head or a rhythmic event.
            if symbol['x']*3<staff['x0']+g*3*3:continue
            if code == 0xE0A4 and symbol['size'] <= g*3.65:
                # A small grace head precedes a full-size head at the same
                # pitch, with its own short staff-crossing stem.
                attached = [l for l in lines if 1.8*g < l['height'] < 2.85*g
                            and abs(l['x0']-symbol['x']-symbol['width']) < g*.45
                            and abs(l['bottom']-symbol['y']) < g*.65]
                following = any(h['code']==code and h['size']>g*3.8
                                and g < h['x']-symbol['x'] < g*2.8
                                and abs(h['y']-symbol['y']) < g*.3 for h in symbols)
                if attached and following:
                    symbol['size'] = min(symbol['size'], g*3.2)
                    symbol['scan_grace'] = True
        elif code in FLAGS:
            # Generic component cuts often turn a head or lyric into a flag.
            # A flag must project from the free endpoint, outside staff ink.
            if top-g*2<symbol['y']<top+g*5:continue
            stems=[l for l in lines if l['height']>g*2 and abs(l['x0']-symbol['x'])<g*.55]
            if not any(min(abs(l['top']-symbol['y']),abs(l['bottom']-symbol['y']))<g*.5 for l in stems):continue
        elif code in RESTS:
            if not top-g<symbol['y']<top+g*5:continue
            if symbol['x']*3<staff['x0']+staff['space']*3:continue
            if any(h['code'] in HEADS and abs(h['x']-symbol['x'])<g*1.4 and abs(h['y']-symbol['y'])<g*1.6 for h in symbols):continue
        elif code in (0xE500,0xE501,0xE502,0xE0F5,0xE0F6):
            continue
        elif code==0xE1E7:
            # Dots require a nearby rhythmic head on the same staff pitch.
            if not any(h['code'] in HEADS and 0<symbol['x']-h['x']<g*2.7 and abs(symbol['y']-h['y'])<g*.65 for h in symbols):continue
        result.append(symbol)
    return result


def matched_rests(binary,systems,symbols):
    """Match complete rest shapes before staff subtraction cuts their strokes."""
    from .scan import templates
    from .importer import HEADS
    result=[]
    for staff in systems:
        g=staff['space'];left,right=round(staff['x0']),round(staff['x1'])
        for item in templates():
            if item['code'] not in (0xE4E5,0xE4E6,0xE4E7,0xE4E8):continue
            for factor in (.9,1.,1.1):
                size=g*4*factor;scale=size/128;a,b,c,d=item['bbox']
                width,height=max(2,round((c-a)*scale)),max(2,round((d-b)*scale))
                kernel=cv2.resize(item['shape'],(width,height),interpolation=cv2.INTER_LINEAR)
                for offset in (-.25,-.12,0,.12,.25):
                    origin=staff['top']+g*(2+offset);top=round(origin+b*scale)
                    if top<0 or top+height>=binary.shape[0]:continue
                    valid=np.ones_like(kernel,np.float32)
                    for row in staff['rows']:
                        y=round(row)-top;valid[max(0,y-2):max(0,y+3)]=0
                    expected=kernel*valid
                    obs=np.float32(binary[top:top+height,left:right]>0)
                    overlap=cv2.matchTemplate(obs,expected,cv2.TM_CCORR)[0]
                    ink=cv2.matchTemplate(obs,valid,cv2.TM_CCORR)[0]
                    q=2*overlap/(ink+expected.sum()+1e-6)
                    peaks=np.flatnonzero((q>.78)&(q>=cv2.dilate(q[None,:],np.ones((1,7),np.uint8))[0]-1e-6))
                    for x in peaks:
                        gx=left+x-a*scale
                        if gx<staff.get('clef_right',left):
                            continue
                        if any(h['code']in HEADS and abs(h['x']*3-gx)<g*1.2 and abs(h['y']*3-origin)<g*2 for h in symbols):continue
                        result.append(dict(code=item['code'],x=gx/3,y=origin/3,width=item['width']*scale/3,size=size/3,scan_error=1-float(q[x])))
    kept=[]
    for rest in sorted(result,key=lambda s:s['scan_error']):
        if any(abs(s['x']-rest['x'])<rest['size']*.2 and abs(s['y']-rest['y'])<rest['size']*.3 for s in kept):continue
        if rest['code']==0xE4E6:
            staff=min(systems,key=lambda s:abs((s['top']+2*s['space'])-rest['y']*3))
            g=staff['space']
            bulbs=[]
            for level in (1.5,2.5):
                y=round(staff['top']+g*level)
                left=max(0,round(rest['x']*3-g))
                band=binary[y-round(g*.16):y+round(g*.16)+1,left:round(rest['x']*3+1.5*g)]
                columns=np.flatnonzero(np.mean(band>0,axis=0)>.70)
                runs=[r for r in np.split(columns,np.flatnonzero(np.diff(columns)>1)+1) if len(r)]
                for bulb,shaft in zip(runs,runs[1:]):
                    if .38*g<len(bulb)<.8*g and len(shaft)<.32*g and shaft[0]-bulb[-1]<.7*g:
                        bulbs.append(np.mean(bulb))
                        break
            if len(bulbs)==2 and .08*g<bulbs[0]-bulbs[1]<.55*g:
                rest['code']=0xE4E7
        kept.append(rest)
    return kept


def grace_candidate(notes, stems, space):
    """Retry a short independent stem followed by a full stem on the same pitch."""
    from .importer import HEADS
    ordered = sorted((h for h in notes if h['code'] in HEADS), key=lambda h:h['x'])
    grace = set()
    for head, following in zip(ordered, ordered[1:]):
        if (following['code'] != head['code'] or abs(following['y']-head['y']) > space*.4
                or not space < following['x']-head['x'] < 2.9*space):
            continue
        def right_stem(h, minimum, maximum):
            return any(minimum*space < s['height'] < maximum*space
                       and abs(s['x0']-h['x']-h['width']) < space*.5
                       and abs(s['bottom']-h['y']) < space*.6 for s in stems)
        if right_stem(head,1.6,2.9) and right_stem(following,3.1,12):
            grace.add(id(head))
    if grace:
        return [dict(h,size=space*3.1,scan_grace=True) if id(h) in grace else h for h in notes]


def align_voices(staff,voices):
    """Locate omitted secondary rests only on an independently complete voice.

    Engraved drum charts can suppress lower-voice rests. Never stretch notes,
    rescale an incomplete controlling voice or conceal overlap/out-of-bar time.
    """
    from fractions import Fraction as F
    complete=[(v,b) for v,b in voices if b['duration_valid'] and b['rhythm']]
    if not complete:return
    _,anchor=min(complete,key=lambda vb:vb[0])
    anchors=[(r['x'],F(r['position'])) for r in anchor['rhythm']]
    n,d=map(int,anchor['time_signature'].split('/'));expected=F(n*4,d)
    for v,bar in voices:
        if bar is anchor or not bar['rhythm']:continue
        aligned=[]
        for r in bar['rhythm']:
            x,t=min(anchors,key=lambda a:abs(a[0]-r['x']))
            if abs(x-r['x'])>staff['space']*.85:
                # An interleaved sixteenth can sit between two eighth-note
                # columns. Require two surrounding, independently read times
                # and a position close to one exact sixteenth subdivision.
                surrounding=next(((a,b) for a,b in zip(anchors,anchors[1:]) if a[0]<r['x']<b[0]),None)
                if surrounding is None:break
                a,b=surrounding
                estimated=a[1]+F(str((r['x']-a[0])/(b[0]-a[0])))*(b[1]-a[1])
                t=F(round(estimated*4),4)
                if abs(t-estimated)>F(9,100):break
            aligned.append((r,t,F(r['duration'])))
        else:
            if any(t<0 or t+dur>expected or (i and t<aligned[i-1][1]+aligned[i-1][2])
                   for i,(_,t,dur) in enumerate(aligned)):
                continue
            for rhythm, position, duration in aligned:
                previous = F(rhythm['position'])
                rhythm['position'] = str(position)
                for hit in [*bar['hits'], *bar.get('tie_continuations', [])]:
                    if 'nominal_start' in hit:
                        if (abs(hit['group_x']-rhythm['x']) >= staff['space']*.85 or
                                F(hit['nominal_start']) != previous):
                            continue
                        shift = position-previous
                        hit['nominal_start'] = str(position)
                        hit['played_start'] = str(F(hit['played_start'])+shift)
                        hit['tick'] = float(F(hit['played_start'])*4)
                    elif (abs(hit['tick']/4-float(previous)) < 1e-6 and
                          abs(hit['source_xy'][0]-rhythm['x']) < staff['space']*1.5):
                        hit['tick'] = float(position*4)

            rests=[];cursor=F(0)
            for r,t,dur in aligned:
                if t>cursor:rests.append(dict(position=str(cursor),duration=str(t-cursor),voice=v,implicit=True))
                cursor=t+dur
            if cursor<expected:rests.append(dict(position=str(cursor),duration=str(expected-cursor),voice=v,implicit=True))
            if not rests:continue
            bar['implicit_voice_rests']=rests
            bar['duration_valid']=True;bar['duration_quarters']=str(expected)
            bar['review']=[r for r in bar['review'] if r['reason']!='음길이 합이 박자표와 달라요']
            if any(F(r['duration']).denominator > 1 for r in rests):
                bar['review'].append(dict(reason='보조 성부에서 나뉜 쉼표의 음가를 확인해 주세요',source='scan-voice'))


def silence(binary,systems,music_digits=False):
    """Read H-rest digits and hanging whole rests from their original ink."""
    from .scan import _components,_classify
    rests=[];whole=[]
    for staff in systems:
        g=staff['space'];left,right=round(staff['x0']),round(staff['x1'])
        middle=(staff['top']+staff['bottom'])/2
        a,b=round(middle-g*.45),round(middle+g*.45)
        mask=cv2.morphologyEx(binary[a:b,left:right],cv2.MORPH_OPEN,np.ones((max(2,round(g*.22)),round(g*4)),np.uint8))
        for x,y,w,h,area,component in _components(mask):
            if w<g*5 or h<g*.25:continue
            x0,x1=left+x,left+x+w
            cy=a+y+h/2
            # Both short end caps distinguish H-rests from staff/ledger lines.
            caps=True
            for xx in (x0,x1-1):
                roi=binary[round(middle-g):round(middle+g),max(0,round(xx-g*2)):round(xx+g*2)+1]
                caps &= bool(roi.size and np.max(np.sum(roi>0,axis=0))>g*.75)
            if not caps:continue
            ta,tb=max(0,round(staff['top']-g*3)),round(staff['top']-g*.25)
            digits=[]
            for dx,dy,dw,dh,_,part in _components(binary[ta:tb,x0:x1]):
                if not g*.8<dh<g*2.5 or not g*.3<dw<g*2:continue
                codes=set(map(ord,'0123456789'))
                if music_digits:
                    codes.update(range(0xe080,0xe08a))
                match=_classify(part,g,codes)
                if match and match[0]<.4 and abs((x0+dx+dw/2)-(x0+x1)/2)<g*5:
                    code=match[1]['code']
                    digits.append((x0+dx,str(code-0xe080) if code>=0xe080 else chr(code),match[0]))
            if digits:
                digits.sort();count=int(''.join(d[1] for d in digits))
                if 1<count<=128:rests.append(dict(top=staff['top']/3,x0=x0/3,x1=x1/3,count=count,digits=digits))
        # A whole rest hangs below the second staff line, in a short, thick
        # rectangle. Restrict the pitch so syllables cannot create silence.
        a,b=round(staff['top']+g*1.12),round(staff['top']+g*1.65)
        patch=binary[a:b,left:right]
        mask=cv2.morphologyEx(patch,cv2.MORPH_OPEN,np.ones((max(2,round(g*.2)),max(2,round(g*.7))),np.uint8))
        for x,y,w,h,area,part in _components(mask):
            if g*.75<w<g*1.8 and h>g*.2:
                whole.append(dict(code=0xE4E3,x=(left+x)/3,y=(staff['top']+g)/3,width=w/3,size=g*4/3))
    return rests,whole


def beam_count(binary,stem,space,heads):
    g=space*3;x=round(stem['x0']*3)
    head_y=float(np.mean([h['y'] for h in heads]))*3
    end=max((stem['top']*3,stem['bottom']*3),key=lambda y:abs(y-head_y))
    up=end<head_y
    # A tilted stem can disappear in a vertical opening one or two beams
    # before its tip. Inspect both sides of the observed end independently.
    a=max(0,round(end-g*2.15))
    b=min(binary.shape[0],round(end+g*2.15))
    counts=[]
    for sign in (-1,1):
        left,right=sorted((round(x+sign*g*.28),round(x+sign*g*1.10)))
        left=max(0,left);right=min(binary.shape[1],right)
        if right-left < g*.6:continue
        levels = np.mean(binary[a:b,left:right]>0,axis=1)>.75
        starts = np.flatnonzero(np.diff(levels.astype(int),prepend=0)==1)
        ends = np.flatnonzero(np.diff(levels.astype(int),append=0)==-1)
        strips = [(first+a,last+a) for first,last in zip(starts,ends) if .34*g <= last-first+1 <= .86*g]
        chain=[]
        for first,last in strips:
            if chain and not .52*g < (first+last-sum(chain[-1]))/2 < 1.06*g:
                chain=[]
            chain.append((first,last))
            if any(lo-.3*g <= end <= hi+.3*g for lo,hi in chain):
                counts.append(len(chain))
    if not counts:
        # A flag curves away from the shaft. Its inner edge reaches farther
        # toward the head at each successive column, unlike a staff line.
        drops=[]
        for distance in (.23,.45,.70):
            col=round(x+distance*g)
            yy=np.rint(end+(1 if up else -1)*np.arange(round(2*g))).astype(int)
            if col>=binary.shape[1] or min(yy)<0 or max(yy)>=binary.shape[0]:break
            ink=np.flatnonzero(binary[yy,col])
            runs=np.split(ink,np.flatnonzero(np.diff(ink)>1)+1)
            stroke=next((r for r in runs if .28*g<=len(r)<=1.15*g),None)
            if stroke is None:break
            drops.append(stroke[0]/g)
        if len(drops)==3 and drops[0]<.75 and all(.09<b-a<.7 for a,b in zip(drops,drops[1:])):
            return 1
        # The curved flag leaves the free stem end toward the notehead. A
        # lyric below a down stem lies in the opposite direction and cannot
        # supply this evidence. Remove all known staff rows from the sample.
        aa,bb=sorted((round(end),round(end+(g*2.1 if up else -g*2.1))))
        aa=max(0,aa);bb=min(binary.shape[0],bb)
        left=max(0,round(x+g*.27));right=min(binary.shape[1],round(x+g*1.5))
        roi=binary[aa:bb,left:right]
        if roi.size:
            from .scan import _components
            for xx,yy,w,h,area,part in _components(roi):
                connected=yy<g*.5 if up else yy+h>roi.shape[0]-g*.5
                if connected and w>g*.45 and h>g*.65 and area>g*g*.22:return 1
        return 0
    return min(3,max(counts))


def hat_controls(binary, systems, symbols):
    """Read isolated rings and plus signs before staff/stem subtraction."""
    from .scan import _classify, _components
    result = []
    for staff in systems:
        g = staff['space']
        top = max(0, round(staff['top']-8*g))
        left, right = round(staff['x0']), round(staff['x1'])
        ink = binary[top:round(staff['top']-1.4*g), left:right]
        hats = [s for s in symbols if s['code'] in (0xE0A9,0xE0B3)
                and staff['top']-2*g <= s['y']*3 <= staff['top']+g]
        heads = [s for s in symbols if s['code'] in (0xE0A4,0xE0A9)
                 and staff['top']-g <= s['y']*3 <= staff['bottom']+g]
        candidates = []
        for x,y,w,h,_,part in _components(ink):
            if not .48*g < h < 1.5*g or not .68 < w/h < 1.4:
                continue
            cx,cy = left+x+w/2, top+y+h/2
            owners = [s for s in hats if abs((s['x']+s['width']/2)*3-cx)<.65*g
                      and 1.5*g < s['y']*3-cy < 7*g]
            contours, tree = cv2.findContours(part,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
            ring = tree is not None and any(node[3]>=0 and cv2.contourArea(c)>.08*w*h
                                           for node,c in zip(tree[0],contours))
            code = 0xE5E7 if ring else 0xE5E5
            match = _classify(part,g,{code})
            if not match or match[0] > (.45 if ring else .23):
                continue
            pad = max(1,round(.35*g))
            band = ink[y:y+h]
            crowded = any(np.count_nonzero(side)>.04*h*pad for side in
                          (band[:,max(0,x-pad):x],band[:,x+w:x+w+pad]))
            candidates.append((cx,cy,w,code,match[0],owners,crowded))
        for cx,cy,w,code,error,owners,crowded in candidates:
            partner = next((other for other in candidates if other[3]!=code and
                            .6*g < abs(other[0]-cx) < 2.3*g and abs(other[1]-cy)<.4*g),None)
            if crowded and partner is None:
                continue
            if not owners and partner is not None:
                owners = partner[5]
            if not owners and code==0xE5E5 and error<.23:
                # An isolated plus can ask for foot closure over a drum hit.
                owners = [s for s in heads if abs((s['x']+s['width']/2)*3-cx)<.6*g
                          and 2*g < s['y']*3-cy < 12*g]
            if not owners:
                continue
            offsets = [(abs((s['x']+s['width']/2)*3-cx),s) for s in owners]
            nearest = min(offset for offset,_ in offsets)
            owner = min((s for offset,s in offsets if offset<=nearest+.22*g),key=lambda s:s['y'])
            result.append(dict(code=code,x=owner['x'],y=cy/3,width=w/3,scan_ink_x=cx/3,
                               size=4*g/3,scan_error=error,hat_owner=[owner['x'],owner['y']]))
    return result


def _head_arc(binary, staff, left, right, sign):
    """Fit the exposed ink between two head edges, allowing a barline crossing."""
    g = staff['space']
    start = round(3*(left['x']+left['width']))
    stop = round(3*right['x'])
    if not .9*g < stop-start < 12*g:
        return None
    center = (left['y']+right['y'])*1.5
    step = round((center-staff['top'])*2/g)
    if not ((step==-1 and sign==-1 and left['code']==0xE0B3) or (step==7 and sign==1)):
        return None
    a,b = sorted((round(center+sign*.20*g),round(center+sign*1.45*g)))
    ink = binary[a:b,start:stop]
    # Remove staff lines and stems by their full-span ink, preserving the
    # shoulder of the arc immediately beside a staff line.
    ink = (ink>0) & (np.mean(ink>0,axis=1,keepdims=True)<.91)
    ys,xs = np.nonzero(ink)
    counts = np.bincount(xs,minlength=stop-start)
    keep = (counts>=1) & (counts<=max(3,.34*g))
    xs_fit = np.flatnonzero(keep)
    if len(xs_fit)<.66*(stop-start):
        return None
    ys_fit = np.bincount(xs,weights=ys,minlength=stop-start)[keep]/counts[keep]
    length = stop-start-1
    u = xs_fit/length
    coefficients = np.polyfit(u,ys_fit,2)
    residual = abs(np.polyval(coefficients,u)-ys_fit)
    valid = residual<max(1,.14*g)
    if valid.sum()<.62*length or not np.any(u[valid]<.22) or not np.any(u[valid]>.78):
        return None
    c = np.polyfit(u[valid],ys_fit[valid],2)
    ends = np.polyval(c,[0,1])+a
    middle = np.polyval(c,.5)+a
    outside = staff['bottom'] if sign==1 else staff['top']
    if min(sign*(ends-outside))<.04*g or sign*(middle-outside)<.36*g:
        return None
    if abs(ends[0]-ends[1])>.36*g or not .17*g < sign*(middle-ends.mean()) < .92*g:
        return None
    return [(start/3,ends[0]/3), (stop/3,ends[1]/3)], middle/3


def ties(binary,systems,symbols):
    from .importer import HEADS
    from .scan import _components,_line
    result=[]
    for staff in systems:
        g=staff['space']
        heads=sorted([s for s in symbols if s['code'] in HEADS and staff['top']-g*2.5<s['y']*3<staff['bottom']+g],key=lambda s:s['x'])
        marked = {tuple(s['hat_owner']) for s in symbols if 'hat_owner' in s}
        hat_steps = {round((h['y']*3-staff['top'])*2/g) for h in heads if (h['x'],h['y']) in marked}
        incoming=[h for h in heads if h['code'] in (0xE0A9,0xE0B3)
                  and (round((h['y']*3-staff['top'])*2/g)<=-2 or (h['x'],h['y']) in marked)
                  and 0<h['x']*3-staff['x0']<g*5]
        for head in incoming:
            hx,hy=head['x']*3,head['y']*3
            x0,x1=max(0,round(hx-g*2)),round(hx+g*.2)
            a,b=max(0,round(hy-g*1.9)),round(hy-g*.3)
            for x,dy,w,h,area,part in _components(binary[a:b,x0:x1]):
                if g*1.2<w<g*2.3 and g*.15<h<g*.9 and area/w<g*.45:
                    result.append(dict(**_line((x0+x)/3,(a+dy)/3,hx/3,(a+dy+h)/3),fill=False,pts=[],path=[('c',)]))
        pairs=[]
        for step in sorted({round((h['y']*3-staff['top'])*2/g) for h in heads}):
            # Ties inside the staff remain reviewable; line crossings and
            # adjacent heads cannot safely prove an arc without more evidence.
            row=[h for h in heads if round((h['y']*3-staff['top'])*2/g)==step]
            for left,right in zip(row,row[1:]):
                if step <= -2 or step in hat_steps:
                    pairs.append((left,right,(-1,1)))
                elif step == -1 and left['code'] == right['code'] == 0xE0B3:
                    pairs.append((left,right,(-1,)))
                elif step == 7 and left['code'] == right['code'] == 0xE0A4:
                    pairs.append((left,right,(1,)))
        for left,right,signs in pairs:
            if left['code']!=right['code'] or abs(left['y']-right['y'])*3>g*.35:continue
            x0=round(left['x']*3+g*.8);x1=round(right['x']*3)
            if x1-x0<g*.9:continue
            y=(left['y']+right['y'])*1.5
            for sign in signs:
                arc = _head_arc(binary,staff,left,right,sign)
                if arc:
                    ends,middle = arc
                    heights = [middle,ends[0][1],ends[1][1]]
                    result.append(dict(**_line(ends[0][0],min(heights),ends[1][0],max(heights)),
                                       fill=False,pts=ends,path=[('c',)]))
                    break
                a,b=sorted((round(y+sign*g*.3),round(y+sign*g*1.55)))
                a=max(0,a);b=min(binary.shape[0],b)
                roi=binary[a:b,x0:x1].copy()
                for row in staff['rows']:
                    yy=round(row)-a;roi[max(0,yy-4):max(0,yy+5)]=0
                roi=cv2.morphologyEx(roi,cv2.MORPH_OPEN,np.ones((1,5),np.uint8))
                valid=np.any(roi>0,axis=0);xs=np.flatnonzero(valid)
                if len(xs)<roi.shape[1]*.65:continue
                profile=np.array([np.flatnonzero(roi[:,xx])[-1 if sign>0 else 0] for xx in xs],float)
                fit=np.polyfit(xs,profile,2);residual=abs(np.polyval(fit,xs)-profile)
                keep=residual<g*.25
                if np.count_nonzero(keep)<roi.shape[1]*.6:continue
                fit=np.polyfit(xs[keep],profile[keep],2)
                ends=np.polyval(fit,[0,roi.shape[1]-1]);mid=np.polyval(fit,(roi.shape[1]-1)/2)
                bow=mid-float(np.mean(ends))
                if abs(ends[0]-ends[1])>g*.4 or not g*.15<sign*bow<g*1.2:continue
                if np.percentile(abs(np.polyval(fit,xs[keep])-profile[keep]),90)>g*.2:continue
                low,high=min(*ends,mid)+a-1,max(*ends,mid)+a+1
                result.append(dict(**_line(x0/3,low/3,x1/3,high/3),fill=False,pts=[],path=[('c',)]))
    return result
