"""Read isolated marks and short directions in their staff and rhythmic context."""
from functools import lru_cache
import math

import cv2
import numpy as np

from .importer import HEADS
from .scan import _classify, _components, _word_templates


@lru_cache(maxsize=1)
def _hat_words():
    words = []
    for word,mask in _word_templates(False,all_hat_styles=True):
        if word not in ('Open','Close','Closed','H.H','H,H','Hi-Hat','Verse','Chorus','Intro','Bridge','Interlude','Int.','Outro'):
            continue
        template = cv2.resize(mask,(48,20),interpolation=cv2.INTER_AREA).astype(np.float32)/255
        words.append((word,mask.shape[1]/mask.shape[0],template))
    return (np.array([name for name,_,_ in words]),np.log([ratio for _,ratio,_ in words]),
            np.stack([mask for _,_,mask in words]))


def paired_hat_words(roi, gap, left, top):
    """Match undistorted ink bounds. Require both halves of a kit direction."""
    boxes = set()
    for extent in (.22,.40,.60):
        kernel = np.ones((2,max(2,round(extent*gap))),np.uint8)
        joined = cv2.dilate(roi,kernel)
        components,_ = cv2.findContours(joined,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for contour in components:
            x,y,w,h = cv2.boundingRect(contour)
            if .55*gap < h < 3.1*gap and 1.2 < w/h < 8:
                xx,yy,ww,hh = cv2.boundingRect(roi[y:y+h,x:x+w])
                if hh and ww:
                    boxes.add((x+xx,y+yy,ww,hh))
    words = []
    for x,y,w,h in sorted(boxes):
        if not .55*gap < h < 3.1*gap or not 1.2 < w/h < 8:
            continue
        crop = roi[y:y+h,x:x+w]
        mask = cv2.resize(crop,(48,20),interpolation=cv2.INTER_AREA).astype(np.float32)/255
        names,ratios,templates = _hat_words()
        delta = abs(math.log(w/h)-ratios)
        ids = np.flatnonzero(delta<.4)
        if len(ids):
            errors = np.mean(np.abs(templates[ids]-mask),axis=(1,2))+.24*delta[ids]
            best = int(errors.argmin())
            if errors[best] < .34:
                words.append(dict(word=str(names[ids[best]]),x=x+left,y=y+top,
                                  width=w,height=h,quality=1-float(errors[best])))
    paired = []
    for w in words:
        if w['word'] in ('Verse','Chorus','Intro','Bridge','Interlude','Int.','Outro'):
            if w['quality']>.75:
                paired.append(w)
            continue
        if w['word'] not in ('Open','Close','Closed'):
            continue
        for prefix in words:
            if prefix['word'] not in ('H.H','H,H','Hi-Hat'):
                continue
            if abs(prefix['y']+prefix['height']-w['y']-w['height'])>.65*gap:
                continue
            separation = max(prefix['x']-w['x']-w['width'],w['x']-prefix['x']-prefix['width'])
            if -.2*gap <= separation < 1.7*gap:
                paired.append(dict(w,anchor=min(prefix['x'],w['x']),direction_first=w['x']<prefix['x']))
                break
    return paired


def _direction_regions(ink, gap):
    # Search the scale pyramid only on text-sized groups. A line of lyrics
    # may connect into a long region, so keep its full horizontal extent.
    joined = cv2.dilate(ink,np.ones((2,max(2,round(1.15*gap))),np.uint8))
    contours,_ = cv2.findContours(joined,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x,y,w,h = cv2.boundingRect(contour)
        if w < 2.45*gap or not .6*gap < h < 3.3*gap:
            continue
        left, top = max(0,x-round(1.2*gap)), max(0,y-round(.55*gap))
        yield left,top,ink[top:y+h+round(.55*gap),left:x+w+round(1.2*gap)]


def navigation(binary, systems, symbols):
    """Keep a navigation sign with the entrance it straddles, including in the left margin."""
    labels = []
    found = []
    for st in systems:
        g = st['space']
        x0 = max(0,round(st['x0']-3*g))
        y0 = max(0,round(st['top']-8*g))
        band = binary[y0:round(st['top']-.3*g),x0:round(st['x1'])]
        for x,y,w,h,_,part in _components(band):
            if not 1.2*g<w<4*g or not 1.8*g<h<4.5*g:
                continue
            match = _classify(part,g,{0xE047,0xE048})
            if not match or match[0]>.19:
                continue
            error,item,size = match
            if item['code']==0xE048:
                contours,tree=cv2.findContours(part,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
                if tree is None or sum(n[3]>=0 and cv2.contourArea(c)>.015*w*h for c,n in zip(contours,tree[0]))!=4:
                    continue
            left=x0+x
            entrance=next((v for v in st['boundaries'][:-1] if left<v<left+w),None)
            anchor=entrance+.2*g if entrance is not None else left
            found.append(dict(code=item['code'],x=anchor/3,y=(y0+y+h)/3,width=w/3,
                              size=size/3,scan_error=error,ink_x=left/3,scan_staff_top=st['top']/3))
    # Only replace a second observation of the same printed symbol.
    for sign in found:
        symbols[:] = [s for s in symbols if not (s['code']==sign['code'] and
                      abs(s['x']-sign['ink_x'])<sign['width'] and abs(s['y']-sign['y'])<sign['size'])]
        symbols.append(sign)
    if not any(s['code'] in (0xE047,0xE048) for s in symbols):
        return labels
    for st in systems:
        g = st['space']
        left = round(st['x0'])
        right = min(binary.shape[1], round(st['x1']+9*g))
        bands = ((st['top']-8*g, st['top']-.2*g),
                 (st['bottom']+.4*g, st['bottom']+6*g))
        for start, stop in bands:
            top = max(0, round(start))
            ink = binary[top:round(stop), left:right]
            if not ink.size:
                continue
            candidates=[]
            regions = list(_direction_regions(ink,g))
            # Print at a line ending can touch a descending stem. Preserve the
            # rightmost direction and its full baseline even if segmentation joins them.
            margin = max(0,round(st['x1']-18*g)-left)
            regions.append((margin,0,ink[:,margin:]))
            for word,mask in _word_templates(False):
                if word not in ('D.S.','D.C.','To Coda','al Coda'):continue
                for size in (1.6,1.8,2.,2.2,2.4,2.5,2.6,2.8):
                    w,h=max(2,round(mask.shape[1]*g*size/128)),max(2,round(mask.shape[0]*g*size/128))
                    if w>ink.shape[1] or h>ink.shape[0]:continue
                    patch=cv2.resize(mask,(w,h),interpolation=cv2.INTER_AREA)
                    for rx,ry,region in regions:
                        if h > region.shape[0] or w > region.shape[1]:
                            continue
                        response=cv2.matchTemplate(region,patch,cv2.TM_CCOEFF_NORMED)
                        minimum={'al Coda':.63,'D.S.':.70,'D.C.':.70}.get(word,.76)
                        ys,xs=np.where((response>minimum)&(response>=cv2.dilate(response,np.ones((3,7),np.uint8))-1e-6))
                        for x,y in zip(xs,ys):
                            candidates.append(dict(word=word,x=left+rx+int(x),y=top+ry+int(y),width=w,height=h,
                                                   quality=float(response[y,x])))
            for c in sorted(candidates,key=lambda c:-c['quality']):
                if c['word'] in ('D.S.','D.C.') and c['quality']<.79 and not any(
                        o['word']=='al Coda' and abs(o['y']-c['y'])<.55*g
                        and -.3*g<o['x']-c['x']-c['width']<2*g for o in candidates):
                    continue
                if c['word']=='al Coda' and not any(o['word'] in ('D.S.','D.C.')
                        and abs(o['y']-c['y'])<.55*g and -.3*g<c['x']-o['x']-o['width']<2*g for o in candidates):
                    continue
                labels.append(dict(c, nav_staff=st['top']/3, above=start < st['top']))
    # Try the conventional above-staff association first when the two search
    # bands overlap. A direction below the last staff still has a single owner.
    unique = []
    for label in sorted(labels, key=lambda c:(c['above'], c['quality']), reverse=True):
        if not any(abs(label['x']-old['x']) < .5*label['height'] and
                   abs(label['y']-old['y']) < .5*label['height'] for old in unique):
            unique.append(label)
    return unique


def _block_letter(part):
    """A sans-serif L has a bare upright and foot; R adds a bowl and diagonal leg."""
    ink = cv2.resize(part, (16, 24), interpolation=cv2.INTER_AREA) > 100
    if ink[:, :6].sum(axis=0).max() < 20:
        return None
    if ink[2:18, 8:].sum() <= 2 and ink[-4:, 9:].sum(axis=1).max() >= 6:
        return 'L'
    contours, hierarchy = cv2.findContours(part, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    bowls = [cv2.boundingRect(c) for c, node in zip(contours, hierarchy[0]) if node[3] >= 0]
    if len(bowls) == 1:
        _, y, w, h = bowls[0]
        height, width = part.shape
        if (y+h < .71*height and w > .25*width and h > .17*height
                and ink[14:17, 6:12].any() and ink[-3:, 12:].any()):
            return 'R'
    return None


def sticking(binary, systems, symbols):
    """An R/L row follows attack columns and shares one text baseline."""
    owners = {}
    for staff in systems:
        g = staff['space']
        left,right = round(staff['x0']),round(staff['x1'])
        heads = [s for s in symbols if s['code'] in HEADS and
                 staff['top']-2*g <= s['y']*3 <= staff['bottom']+.5*g]
        for top,bottom in ((staff['top']-9*g,staff['top']-1.6*g),
                           (staff['bottom']+.7*g,staff['bottom']+3.8*g)):
            top=max(0,round(top))
            ink=binary[top:round(bottom),left:right]
            candidates=[]
            for x,y,w,h,_,part in _components(ink):
                if not .8*g<h<2.1*g or not .55*h<w<1.35*h:continue
                cx=left+x+w/2
                if not any(abs((s['x']+s['width']/2)*3-cx)<.9*g for s in heads):continue
                side=max(1,round(.38*g))
                if any(np.count_nonzero(a) > .04*side*h for a in
                       (ink[y:y+h,max(0,x-side):x],ink[y:y+h,x+w:x+w+side])):continue
                match=_classify(part,g,{ord('R'),ord('L')})
                if match and match[0]<.25:
                    candidates.append((chr(match[1]['code']),cx/3,(top+y+h)/3,match[0]))
                else:
                    letter = _block_letter(part)
                    if letter:
                        # Weak template evidence requires another letter on the baseline.
                        candidates.append((letter,cx/3,(top+y+h)/3,.25))
            for c in candidates:
                if sum(abs(c[2]-o[2])*3 < .4*g for o in candidates)>=2 or c[3]<.13:
                    # Adjacent systems can share a search band. Assign the
                    # printed baseline to the nearest qualifying staff once.
                    label, x, baseline, _ = c
                    distance = max(0, staff['top']-baseline*3, baseline*3-staff['bottom'])/g
                    key = (round(x*3), round(baseline*3))
                    if key not in owners or distance < owners[key][0]:
                        owners[key] = distance, (staff['top']/3, label, x, baseline)
    return [row for _, row in owners.values()]

def accents(binary, systems, symbols):
    """An accent has two separated strokes that converge toward the right."""
    marks = []
    for staff in systems:
        g=staff['space'];left=round(staff['x0'])
        top=max(0,round(staff['top']-8*g))
        band=binary[top:round(staff['top']-.4*g),left:round(staff['x1'])]
        heads=[s for s in symbols if s['code'] in HEADS and staff['top']-2*g<s['y']*3<staff['bottom']+g]
        for x,y,w,h,_,part in _components(band):
            marcato = .65*g < w < 1.65*g and .8*g < h < 1.9*g and .53 < w/h < 1.25
            if marcato:
                slices = [np.flatnonzero(part[round((h-1)*f)]) for f in (.2,.5,.8)]
                if all(len(sl) for sl in slices):
                    outer = slices[-1]
                    widths = [sl[-1]-sl[0]+1 for sl in slices]
                    marcato = (widths[0] < widths[1] < widths[2] and widths[0] < .56*w
                               and np.max(np.diff(outer),initial=0) > .28*w
                               and abs(slices[0].mean()-(outer[0]+outer[-1])/2) < .22*w)
                else:
                    marcato = False
            if not marcato and not (1.35*g<w<2.4*g and .55*g<h<1.55*g and 1.25<w/h<3):
                continue
            cy=top+y+h/2
            cx=left+x+w/2
            if not any(abs((s['x']+s['width']/2)*3-cx)<.8*g and
                       1.4*g<s['y']*3-cy<8*g for s in heads):continue
            pad=max(1,round(.35*g))
            neighbors=(band[y:y+h,max(0,x-pad):x],band[y:y+h,x+w:x+w+pad])
            if any(np.count_nonzero(region)>.05*h*pad for region in neighbors):continue
            if marcato:
                marks.append(dict(code=0xE4AC,x=(left+x)/3,y=cy/3,width=w/3,size=4*g/3,
                                  scan_staff_top=staff['top']/3,scan_error=.12))
                continue
            columns=[np.flatnonzero(part[:,round((w-1)*f)]) for f in (.2,.5,.8)]
            if not all(len(c)>0 for c in columns):continue
            spans=[c[-1]-c[0]+1 for c in columns]
            if not spans[0]>spans[1]>spans[2] or spans[0]<.64*h or spans[2]>.57*h:continue
            if np.max(np.diff(columns[0]),initial=0)<.26*h:continue
            if abs(np.mean([columns[0][0],columns[0][-1]])-columns[2].mean())>.24*h:continue
            marks.append(dict(code=0xE4A0,x=(left+x)/3,y=cy/3,width=w/3,size=4*g/3,
                              scan_staff_top=staff['top']/3,scan_error=.12))
    return marks


def stem_slashes(binary, bar, space):
    """Count short diagonal strokes crossing both sides of a printed drum stem."""
    g = 3*space
    notes = {}
    for hit in bar['hits']:
        notes.setdefault((hit.get('voice'),hit.get('group_x')), []).append(hit)
    for row in bar['rhythm']:
        chord = notes.get((row.get('voice'),row.get('x')))
        if not chord or not row.get('stem') or any(h['source_head'] != '0xe0a4' for h in chord):
            continue
        owner = min(chord, key=lambda h:h['source_xy'][1])
        if owner.get('tremolo_slashes'):
            continue
        cx, stem_top, stem_bottom = (3*v for v in row['stem'])
        a, b = max(0,round(stem_top+.5*g)), min(binary.shape[0],round(stem_bottom-.5*g))
        if b-a < g or cx-g < 0 or cx+g >= binary.shape[1]:
            continue
        centers = []
        for offset in (-.4, .4):
            column = binary[a:b,round(cx+offset*g)] > 0
            edges = np.diff(np.r_[False,column,False].astype(int))
            runs = zip(np.flatnonzero(edges==1),np.flatnonzero(edges==-1))
            centers.append([a+(lo+hi-1)/2 for lo,hi in runs if .22*g <= hi-lo <= .68*g])
        count = 0
        for left in centers[0]:
            for right in centers[1]:
                if not .18*g <= left-right <= .52*g:
                    continue
                y = (left+right)/2
                head_distance = min(abs(y-3*h['source_xy'][1]) for h in chord)
                if not g <= head_distance <= 2.25*g:
                    continue
                # A beam continues horizontally past the narrow slash.
                if any(binary[round(y-sign*.42*g),round(cx+sign*g)] for sign in (-1,1)):
                    continue
                count += 1
                break
        if 1 <= count <= 3:
            owner['tremolo_slashes'] = count
