"""CPU-only, deterministic raster percussion adapter; no learned model.

Pixels are the only input. OFL Bravura/Tinos glyphs supply shape templates, not
reference scores. Geometry is expressed in points for the existing interpreter.
The inverse homography keeps source crops on the *original* photographed page.
Every scan measure stays reviewable: template error is not a probability.
"""
from functools import lru_cache
import math
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from backend.app.scores.importer import HEADS, RESTS, FLAGS, KNOWN, UnsupportedPDF

FONTS = Path(__file__).with_name('fonts')
PIXELS_PER_POINT = 3.0
MAX_PIXELS = 12_000_000
HEAD_SIMILARITY = .86


def _clusters(values, distance=2):
    groups = []
    for value in sorted(values):
        if groups and value-groups[-1][-1] <= distance:
            groups[-1].append(value)
        else:
            groups.append([value])
    return [float(np.mean(group)) for group in groups]


def _ordered_quad(points):
    points = np.asarray(points, np.float32).reshape(4, 2)
    result = np.empty((4, 2), np.float32)
    sums = points.sum(axis=1)
    differences = np.diff(points, axis=1).ravel()
    result[0], result[2] = points[np.argmin(sums)], points[np.argmax(sums)]
    result[1], result[3] = points[np.argmin(differences)], points[np.argmax(differences)]
    return result


def rectify(gray):
    """Find a bright paper quadrilateral, then remove residual staff-line tilt."""
    h, w = gray.shape
    mask = np.uint8(gray > 125)*255
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    transform = np.eye(3)
    paper = False
    if contours:
        contour = max(contours, key=cv2.contourArea)
        polygon = cv2.approxPolyDP(contour, cv2.arcLength(contour, True)*.015, True)
        fraction = cv2.contourArea(contour)/(h*w)
        if len(polygon)!=4 and .4 < fraction < .985:
            # A dark printed stroke reaching the paper edge can indent the
            # component without changing any of the four camera corners.
            hull=cv2.convexHull(contour)
            if cv2.contourArea(contour)>.96*cv2.contourArea(hull):
                polygon=cv2.approxPolyDP(hull,cv2.arcLength(hull,True)*.015,True)
        if len(polygon) == 4 and .4 < fraction < .985:
            corners = _ordered_quad(polygon)
            width = int(round((np.linalg.norm(corners[1]-corners[0])+np.linalg.norm(corners[2]-corners[3]))/2))
            height = int(round((np.linalg.norm(corners[3]-corners[0])+np.linalg.norm(corners[2]-corners[1]))/2))
            dest = np.float32([[0, 0], [width-1, 0], [width-1, height-1], [0, height-1]])
            transform = cv2.getPerspectiveTransform(corners, dest)
            gray = cv2.warpPerspective(gray, transform, (width, height), borderValue=255)
            paper = True
    edges = cv2.Canny(gray, 60, 180)
    segments = cv2.HoughLinesP(edges, 1, np.pi/1800, threshold=100,
                               minLineLength=gray.shape[1]*.25, maxLineGap=12)
    angles = []
    if segments is not None:
        for x0, y0, x1, y1 in segments[:, 0]:
            angle = math.degrees(math.atan2(y1-y0, x1-x0))
            if abs(angle) < 8:
                angles.append(angle)
    tilt = float(np.median(angles)) if angles else 0.
    if abs(tilt) > .025:
        h, w = gray.shape
        affine = cv2.getRotationMatrix2D((w/2, h/2), tilt, 1)
        gray = cv2.warpAffine(gray, affine, (w, h), borderValue=255)
        transform = np.vstack([affine, [0, 0, 1]]) @ transform
    # Large closing estimates smooth illumination; adaptive threshold handles
    # shadows locally without a trained denoiser or an OCR engine.
    background = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
    normalized = cv2.divide(gray, np.maximum(background, 1), scale=255)
    binary = cv2.adaptiveThreshold(normalized, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, 31, 12)
    return binary, transform, dict(paper_boundary=paper, deskew_degrees=tilt)


def staff_systems(binary):
    h, w = binary.shape
    horizontal = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((1, max(30, w//24)), np.uint8))
    # Short collinear sections survive low-DPI JPEG gaps in staff lines.
    # Keep the long opening for symbol extraction so note strokes survive.
    tracks = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((1, max(21,w//64)), np.uint8))
    row_count = np.count_nonzero(tracks, axis=1)
    ys = _clusters(np.flatnonzero(row_count > w*.18))
    systems = []
    candidates = []
    for i in range(len(ys)-4):
        five = ys[i:i+5]
        gaps = np.diff(five)
        gap = float(np.mean(gaps))
        if 4 < gap < 40 and np.max(np.abs(gaps-gap)) < max(1.8, gap*.16):
            peaks = [row_count[max(0, round(y)-2):round(y)+3].max() for y in five]
            quality = np.mean(peaks)/w - np.std(gaps)/gap
            candidates.append((quality, five, gap))
    for _, five, gap in sorted(candidates, reverse=True):
        if any(s['top'] <= five[-1] and five[0] <= s['bottom']+1 for s in systems):
            continue
        # A beam above the staff can also cover most of a row. Select the
        # most regular five-line group before assigning any rows to a staff.
        votes = sum((tracks[max(0, round(y)-2):round(y)+3].max(axis=0)>0).astype(int) for y in five)
        xs = np.flatnonzero(votes >= 3)
        if len(xs):
            systems.append(dict(x0=float(xs[0]), x1=float(xs[-1]), top=five[0],
                                bottom=five[-1], space=gap, rows=five))
    return sorted(systems, key=lambda s: s['top']), horizontal


def _shape(mask):
    small = cv2.resize(np.float32(mask > 0), (32, 32), interpolation=cv2.INTER_AREA)
    return small


@lru_cache(maxsize=1)
def templates():
    catalog = []
    codes = sorted(KNOWN | {0xE0A2, 0xE0A3, 0xE0A4, 0xE0A9})
    for name, characters in [('Bravura.otf', ''.join(chr(c) for c in codes)),
                             ('Tinos-Regular.ttf', '0123456789=Hh.RLOpenClosridecymDSFato,')]:
        font = ImageFont.truetype(str(FONTS/name), 128)
        for char in sorted(set(characters)):
            bbox = font.getbbox(char, anchor='ls')
            x0, y0, x1, y1 = bbox
            if x1 <= x0 or y1 <= y0:
                continue
            image = Image.new('L', (x1-x0, y1-y0))
            ImageDraw.Draw(image).text((-x0, -y0), char, fill=255, font=font, anchor='ls')
            mask = np.asarray(image) > 100
            # Crop actual ink: advance/bearings still stored separately.
            yy, xx = np.nonzero(mask)
            if not len(xx):
                continue
            left, right, top, bottom = xx.min(), xx.max()+1, yy.min(), yy.max()+1
            ink = mask[top:bottom, left:right].astype(np.uint8)*255
            catalog.append(dict(code=ord(char), shape=_shape(ink),
                                bbox=(x0+left, y0+top, x0+right, y0+bottom),
                                width=font.getlength(char), music=name == 'Bravura.otf'))
    # Reuse ROUND-11B's distributed OFL Edwin outlines for MuseScore labels.
    # These are font resources, never glyphs extracted from a user's PDF.
    import json
    from .outline import contours
    dictionary=json.loads((FONTS.parent/'data/outline-glyphs.json').read_text(encoding='utf-8'))
    for row in dictionary['glyphs']:
        if row['family'] not in ('Edwin','Tinos-Bold','Tinos-Italic','Tinos-BoldItalic') or row['code'] not in set(map(ord,'0123456789=Hh.ROpenClosridecymDSFato,')):continue
        paths=contours([(op,*[(x*128,-y*128) for x,y in ps]) for op,*ps in row['path']])
        if not paths:continue
        points=np.concatenate(paths);lo=np.floor(points.min(axis=0));hi=np.ceil(points.max(axis=0))
        if min(hi-lo)<1:continue
        mask=np.zeros(tuple((hi-lo).astype(int)[::-1]),np.uint8)
        cv2.fillPoly(mask,[np.round(p-lo).astype(np.int32) for p in paths],255)
        catalog.append(dict(code=row['code'],shape=_shape(mask),bbox=(*lo,*hi),
                            width=row['advance']*128,music=False,family=row['family']))
    return catalog


@lru_cache(maxsize=128)
def _allowed_templates(codes):
    return [item for item in templates() if item['code'] in codes]


def _classify(mask, gap, allowed):
    h, w = mask.shape
    shape = _shape(mask)
    ranked = []
    for item in _allowed_templates(frozenset(allowed)):
        x0, y0, x1, y1 = item['bbox']
        ratio = (x1-x0)/(y1-y0)
        ratio_error = abs(math.log((w/h)/ratio))
        size = math.sqrt((w*h)/((x1-x0)*(y1-y0)))*128
        expected = gap*4 if item['music'] else gap*2.7
        size_error = abs(math.log(size/expected))
        if ratio_error > 1.05 or size_error > .9:
            continue
        # Symmetric foreground distance preserves holes and X crossings better
        # than a single correlation score on sparse glyphs.
        error = float(np.mean(np.abs(shape-item['shape']))) + .16*ratio_error + .10*size_error
        ranked.append((error, item, size))
    if not ranked:
        return None
    error, item, size = min(ranked, key=lambda p: p[0])
    return error, item, size


def _digit(mask, gap):
    # Distinguish 3/8 and 1/7 using the enclosed counters in the original
    # digit. Small JPEG pinholes and broken counters remain uncertain.
    _, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    holes = sum(c[3] >= 0 for c in hierarchy[0]) if hierarchy is not None else 0
    compatible = ('12357' if holes == 0 else '0469' if holes == 1 else '8')
    all_digits = set(map(ord, '0123456789'))
    best = _classify(mask, gap, all_digits)
    if best and chr(best[1]['code']) not in compatible:
        alternate = _classify(mask, gap, set(map(ord, compatible)))
        if alternate and alternate[0] <= best[0]+.065:
            return alternate
    return best


def _line(x0, top, x1, bottom):
    return dict(x0=float(x0), x1=float(x1), top=float(top), bottom=float(bottom),
                width=float(x1-x0), height=float(bottom-top))


def _components(mask):
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    for index in range(1, count):
        x, y, w, h, area = map(int, stats[index])
        if area >= 2:
            yield x, y, w, h, area, np.uint8(labels[y:y+h, x:x+w] == index)*255


@lru_cache(maxsize=3)
def _word_templates(printed_layout=False, all_hat_styles=False):
    """Whole conventional directions retain evidence lost by tiny letter cuts."""
    import json
    from .outline import contours
    data=json.loads((FONTS.parent/'data/outline-glyphs.json').read_text(encoding='utf-8'))['glyphs']
    result=[]
    for family in ('Tinos-Regular','Tinos-Bold','Tinos-Italic','Tinos-BoldItalic','Edwin'):
        letters={g['code']:g for g in data if g['family']==family}
        outlines={}
        navigation = (('D.S.', 'D.C.', 'Fine', 'Coda', 'To Coda', 'al Coda',
                       'OPEN','open','CLOSE','close','CLOSED','closed')
                      if family in ('Tinos-Regular','Tinos-Bold','Edwin') else ())
        words = ('Open','Close','Closed','Ride','H.H','H,H','Hi-Hat')
        if not printed_layout:
            words += navigation or (('OPEN','CLOSE','CLOSED','open','close') if all_hat_styles else ())
            if all_hat_styles:
                words += ('Verse','Chorus','Intro','Bridge','Interlude','Int.','Outro')
        for word in words:
            paths=[];cursor=0
            for char in word:
                if char == ' ':
                    cursor += .25
                    continue
                glyph=letters[ord(char)]
                if char not in outlines:
                    outlines[char]=contours([(op,*[(x*128,-y*128) for x,y in ps]) for op,*ps in glyph['path']])
                paths.extend(stroke+[cursor*128,0] for stroke in outlines[char])
                cursor+=glyph['advance']
            pts=np.concatenate(paths);lo=np.floor(pts.min(axis=0));hi=np.ceil(pts.max(axis=0))
            mask=np.zeros(tuple((hi-lo).astype(int)[::-1]),np.uint8)
            cv2.fillPoly(mask,[np.round(p-lo).astype(np.int32) for p in paths],255)
            label=word.capitalize() if word.lower() in ('open','close','closed') else word
            result.append((label,mask))
    return result


def _labels(binary,systems,printed_layout=False):
    from .scan_marks import paired_hat_words
    labels=[]
    for staff in systems:
        gap=staff['space'];left,right=int(staff['x0']),int(staff['x1'])
        top=max(0,round(staff['top']-gap*9));bottom=round(staff['top']-gap*1.8)
        roi=binary[top:bottom,left:right]
        if min(roi.shape)<3:continue
        # Join neighboring letter strokes and match only around text-sized ink.
        joined = cv2.dilate(roi, np.ones((3, max(3, round(gap*.7))), np.uint8))
        contours, _ = cv2.findContours(joined, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        regions = []
        pad = max(2, round(gap*.4))
        for contour in contours:
            x, y, width, height = cv2.boundingRect(contour)
            if width < gap*1.45 or not gap*.65 < height < gap*3.3:
                continue
            rx, ry = max(0,x-pad), max(0,y-pad)
            regions.append((rx, ry, roi[ry:y+height+pad, rx:x+width+pad]))
        if not regions:
            continue
        paired = paired_hat_words(roi,gap,left,top) if not printed_layout else []
        candidates=[]
        for word,mask in _word_templates(printed_layout):
            for factor in ((1.8,2.2,2.4,2.6,2.8,3.) if printed_layout else (1.2,1.4,1.6,1.8,2.)):
                scale=gap*factor/128
                w,h=max(2,round(mask.shape[1]*scale)),max(2,round(mask.shape[0]*scale))
                if h>=roi.shape[0] or w>=roi.shape[1]:continue
                template=cv2.resize(mask,(w,h),interpolation=cv2.INTER_AREA)
                for rx, ry, region in regions:
                    if h > region.shape[0] or w > region.shape[1] or h < .50*(region.shape[0]-2*pad):
                        continue
                    response=cv2.matchTemplate(region,template,cv2.TM_CCOEFF_NORMED)
                    threshold=({'Ride':.70,'Closed':.56,'Hi-Hat':.65}.get(word,.74) if printed_layout else .74)
                    if response.max()<threshold:
                        continue
                    ys,xs=np.where((response>=threshold)&(response>=cv2.dilate(response,np.ones((3,5),np.uint8))-1e-6))
                    for x,y in zip(xs,ys):candidates.append(dict(word=word,x=left+rx+int(x),y=top+ry+int(y),width=w,height=h,quality=float(response[y,x])))
        kept=[]
        for item in sorted(candidates,key=lambda c:-c['quality']):
            if any(abs(c['x']-item['x'])<gap and abs(c['y']-item['y'])<gap for c in kept):continue
            kept.append(item)
        for item in kept:
            if item['word'].startswith(('Open','Clos')):
                prefixes = [c for c in kept if c['word'] in ('H.H','H,H','Hi-Hat')
                            and abs(c['y']-item['y'])<gap*.8 and abs(c['x']-item['x'])<gap*12]
                if not prefixes:
                    continue
                prefix=min(prefixes,key=lambda c:abs(c['x']-item['x']))
                item['anchor']=min(item['x'],prefix['x'])
                item['direction_first']=item['x']<prefix['x']
            if item['word'] in ('H.H','H,H','Hi-Hat'):
                continue
            labels.append(item)
        labels.extend(w for w in paired if not any(abs(w['x']-q['x'])<gap and abs(w['y']-q['y'])<gap for q in labels))
    return labels


def _filled_diamond(binary, head, gap):
    """Check for a solid tapered center above and below the masked staff line."""
    cx = round(3*(head['x']+head['width']/2))
    cy = round(3*head['y'])
    radius = round(.67*gap)
    if cx-radius<0 or cx+radius>=binary.shape[1]:
        return False
    for sign in (-1,1):
        widths = []
        for depth in (.20,.35):
            row = binary[cy+sign*round(depth*gap),cx-radius:cx+radius+1]
            if not row[radius]:
                return False
            empty = np.flatnonzero(row==0)
            near = empty[empty<radius]
            far = empty[empty>radius]
            a = near[-1]+1 if near.size else 0
            b = far[0] if far.size else len(row)
            if min(radius-a,b-1-radius)<.06*gap:
                return False
            widths.append(b-a)
        if widths[0]<.49*gap or widths[1]>=widths[0] or widths[1]>.85*gap:
            return False
    return True


def _matched_heads(binary, staff, stems, threshold=HEAD_SIMILARITY, unresolved=None):
    """Match ink at staff pitches before destructive stem/beam removal.

    Staff rows are masked in both operands. A narrow stem may touch either
    side of a head, so connected-component size cannot determine its scale.
    No reference coordinates, filenames or score answers enter this detector.
    """
    gap=staff['space']; candidates=[]
    provisional = []
    left,right=int(staff['x0']),int(staff['x1'])
    band_top=max(0,round(staff['top']-3*gap))
    band=binary[band_top:round(staff['top']+gap),left:right]
    thick_lines=cv2.morphologyEx(band,cv2.MORPH_OPEN,
                                 np.ones((max(3,round(.34*gap)),round(2.3*gap)),np.uint8))
    # Some drum engravers use an oblique filled lozenge. Compare a sheared
    # rounded rectangle as well as the symmetric OFL diamond.
    yy,xx=np.mgrid[-1:1:32j,-1:1:32j]
    lozenge=dict(code=0xE0DB,bbox=(0,-16,44,16),width=44,
                 shape=np.float32((abs((xx+.43*yy)/.72)**5+abs(yy)**8)<=1))
    for item,stroke in [(t,s) for t in (*templates(),lozenge) for s in ((0,1) if t['code'] in (0xE0A9,0xE0B3) else (0,))]:
        if item['code'] not in (0xE0A3,0xE0A4,0xE0A9,0xE0B3,0xE0DB):continue
        factors = (.9,1.,1.1,1.45,1.55) if item['code']==0xE0B3 and threshold>=HEAD_SIMILARITY else (.9,1.,1.1)
        for factor in factors:
            size=gap*4*factor; scale=size/128
            a,b,c,d=item['bbox']
            width,height=max(2,round((c-a)*scale)),max(2,round((d-b)*scale))
            kernel=cv2.resize(item['shape'],(width,height),interpolation=cv2.INTER_LINEAR)
            # PDF rasterisation/JPEG thickens thin diagonals by about one
            # sample. Keep an OFL template, with an explicit stroke operation.
            if stroke:
                kernel=cv2.dilate(kernel,np.ones((2,2),np.uint8))
            steps=(-3,-2,-1,0,3,9) if item['code']==0xE0A9 else (-3,-2,-1,0) if item['code']==0xE0B3 else (1,2,3,5,7)
            if item['code']==0xE0DB:
                steps=(0,)
            for step in steps:
                origin=staff['top']+step*gap/2
                y=round(origin+b*scale)
                if y<0 or y+height>=binary.shape[0]:continue
                # Permit small residual curvature and raster phase shifts.
                for offset in (-1,0,1):
                    top=y+offset
                    valid=np.ones_like(kernel,np.float32)
                    if item['code']==0xE0A9 or (item['code']==0xE0B3 and factor<1.4):
                        edge=max(1,round(gap*.24))
                        valid[:,:edge]=0;valid[:,-edge:]=0
                    mask_rows = staff['rows']
                    if step < 0 and step % 2 == 0 and threshold>=HEAD_SIMILARITY:
                        mask_rows = [*mask_rows, origin]
                    for row in mask_rows:
                        yy=round(row)-top
                        valid[max(0,yy-1):max(0,yy+2)]=0
                    expected=kernel*valid
                    if expected.sum()<3:continue
                    observed=np.float32(binary[top:top+height,left:right]>0)
                    overlap=cv2.matchTemplate(observed,expected,cv2.TM_CCORR)[0]
                    ink=cv2.matchTemplate(observed,valid,cv2.TM_CCORR)[0]
                    quality=2*overlap/(ink+expected.sum()+1e-6)
                    required=threshold
                    if threshold<HEAD_SIMILARITY:
                        required=max(threshold,.90) if item['code']==0xE0B3 else threshold
                    large_ring = item['code']==0xE0B3 and factor>=1.4
                    if large_ring:
                        required=.76
                    elif item['code']==0xE0B3:
                        required=max(required,.91)
                    elif item['code']==0xE0DB:
                        required=max(required,.90)
                    if item['code']==0xE0A9 and step==-3:
                        required=max(required, HEAD_SIMILARITY)
                    crossed = item['code'] in (0xE0A9, 0xE0B3) and step <= 0
                    floor = required-.055 if crossed and unresolved is not None else required
                    peaks=np.flatnonzero((quality>=floor)&(quality>=cv2.dilate(quality[None,:],np.ones((1,5),np.uint8))[0]-1e-6))
                    for x in peaks:
                        if item['code']==0xE0B3:
                            cx=x+width//2
                            part=thick_lines[max(0,top-band_top):max(0,top+height-band_top),cx]
                            if np.count_nonzero(part) >= .32*gap:
                                continue
                            # A stem can supply one side of a false circle.
                            # Require ink on both outer arcs away from staff lines.
                            patch=observed[:,x:x+width]
                            edge=max(2,round(width*.22))
                            # The small template omits its sides during the peak search.
                            # Validate those arcs on the original ink as well: a bare
                            # stem beside a plain X can match the masked center.
                            arcs = kernel.copy()
                            for row in mask_rows:
                                yy=round(row)-top
                                arcs[max(0,yy-1):max(0,yy+2)] = 0
                            if any(np.sum(patch[:,side]*arcs[:,side]) < .52*np.sum(arcs[:,side])
                                   for side in (slice(None,edge),slice(-edge,None))):
                                continue
                        gx=left+x-a*scale; gy=origin+offset
                        attached=any(min(abs(s['x0']*3-gx),abs(s['x0']*3-(gx+item['width']*scale)))<gap*.45
                                     and s['top']*3-gap*.6<=gy<=s['bottom']*3+gap*.6
                                     and (threshold>=HEAD_SIMILARITY or item['code']!=0xE0A9 or s['top']*3+gap*1.5<gy) for s in stems)
                        if not attached and item['code'] not in (0xE0A2,0xE0A3):continue
                        if quality[x] < required:
                            # A broad beam crossing the box also scores against the outer ring.
                            beam = thick_lines[max(0,top-band_top):max(0,top+height-band_top),x+width//2]
                            if np.count_nonzero(beam) >= .28*gap:
                                continue
                            provisional.append((gx/3, gy/3))
                            continue
                        candidates.append(dict(code=item['code'],x=gx/3,y=gy/3,width=item['width']*scale/3,
                                               size=size/3,scan_error=1-float(quality[x]),scan_detector='masked-template',
                                               ring_evidence=large_ring,oblique=item is lozenge))
    kept=[]
    for item in sorted(candidates,key=lambda s:s['scan_error']-.12*s['ring_evidence']):
        neighbor=next((s for s in kept if abs(s['x']-item['x'])<gap*.6/3 and abs(s['y']-item['y'])<gap*.65/3),None)
        if neighbor:
            if neighbor['code']!=item['code'] and abs(neighbor['scan_error']-item['scan_error'])<.05:
                neighbor['ambiguous_head']=True
            continue
        kept.append(item)
    if unresolved is not None:
        space = gap/3
        seen = set()
        for x, y in provisional:
            # Only an otherwise independently read stem can support this
            # candidate. Suppress shoulders of a head on the adjacent space.
            column = [h for h in kept if abs(h['x']-x) < .65*space]
            if not column or any(abs(h['y']-y) < .85*space for h in column):
                continue
            key = round(x/space), round((y-staff['top']/3)*2/space)
            if key not in seen:
                unresolved.append(dict(reason='같은 기둥 위에 흐린 심벌 머리가 있는지 확인해 주세요',
                                       source='scan-head', x=x, y=y))
                seen.add(key)
    # A large circled X also matches a small plain X displaced into either
    # half of its ink. Compare ink centres (the glyph origins are left edges).
    rings=[s for s in kept if s['ring_evidence']]
    def inside_ring(head):
        cx=head['x']+head['width']/2
        return any(abs(cx-r['x']-r['width']/2)<r['width']*.42
                   and abs(head['y']-r['y'])<r['width']*.44 for r in rings)
    kept = [s for s in kept if s['ring_evidence'] or s['code'] not in (0xE0A9,0xE0B3) or not inside_ring(s)]
    for head in kept:
        if (head['code'] in (0xE0A9,0xE0B3,0xE0DB) and not head['ring_evidence'] and not head['oblique']
                and abs(head['y']*3-staff['top'])<.28*gap and _filled_diamond(binary,head,gap)):
            head.update(code=0xE0DB, solid_bell=True)
    return kept


def _extract(binary, systems, horizontal, printed_layout=False):
    symbols, chars, lines, curves, unresolved = [], [], [], [], []
    horizontal = horizontal.copy()
    for staff in systems:
        for row in staff['rows']:
            horizontal[max(0, int(row)-2):int(row)+3, int(staff['x0']):int(staff['x1'])+1] = 255
    # Restore crossings through staff lines while erasing their horizontal tails.
    above = np.zeros_like(binary)
    below = np.zeros_like(binary)
    above[3:] = binary[:-3]
    below[:-3] = binary[3:]
    crossing = cv2.dilate(above, np.ones((1, 5), np.uint8)) & cv2.dilate(below, np.ones((1, 5), np.uint8))
    without_staff = binary & (cv2.bitwise_not(horizontal) | crossing)
    for staff in systems:
        gap = staff['space']
        left, right = max(0, int(staff['x0'])), min(binary.shape[1], int(staff['x1'])+1)
        top = max(0, int(staff['top']-gap*10))
        bottom = min(binary.shape[0], int(staff['bottom']+gap*5))
        # Each system has exclusive vertical territory so title/nearby systems
        # cannot contribute a second copy of one glyph.
        previous = [s for s in systems if s['top'] < staff['top']]
        following = [s for s in systems if s['top'] > staff['top']]
        if previous:
            top = max(top, int((previous[-1]['bottom']+staff['top'])/2))
        if following:
            bottom = min(bottom, int((staff['bottom']+following[0]['top'])/2))
        roi = without_staff[top:bottom, left:right].copy()
        vertical = cv2.morphologyEx(binary[top:bottom, left:right], cv2.MORPH_OPEN, np.ones((max(5, int(gap*1.8)), 1), np.uint8))
        bar_xs = []
        line_start = len(lines)
        vertical_components=list(_components(vertical))
        clefs=[(x,y,w,h) for x,y,w,h,_,_ in vertical_components
               if gap*.35<w<gap*.7 and gap*1.8<h<gap*2.3
               and x<gap*4 and abs(top+y-staff['top']-gap)<gap*.3]
        clefs=[a for a in clefs if any(a!=b and gap*.55<abs(a[0]-b[0])<gap*1.1 and abs(a[1]-b[1])<gap*.3 for b in clefs)]
        staff['clef_right']=left+max((x+w for x,y,w,h in clefs),default=0)
        for x, y, w, h, area, component in vertical_components:
            if (x,y,w,h) in clefs:continue
            if w > gap*.55:
                continue
            cx = left+x+(w-1)/2
            y0, y1 = top+y, top+y+h-1
            lines.append(_line(cx/3, y0/3, cx/3, y1/3))
            if abs(y0-staff['top']) <= gap*.35 and abs(y1-staff['bottom']) <= gap*.35:
                bar_xs.append(cx)
        matched_heads=_matched_heads(binary,staff,[s for s in lines[line_start:] if s['height']>gap/3],.78 if printed_layout else HEAD_SIMILARITY,unresolved)
        symbols.extend(matched_heads)
        # A full-height stem carrying a matched head is not a measure edge.
        bar_xs = [x for x in bar_xs if not any(
            min(abs(x-head['x']*3), abs(x-(head['x']+head['width'])*3)) < .4*gap
            and staff['top']-.3*gap <= head['y']*3 <= staff['bottom']+.3*gap
            for head in matched_heads)]
        head_boxes=[]
        for head in matched_heads:
            template=next(t for t in templates() if t['code']==head['code'])
            a,b,c,d=template['bbox'];scale=head['size']*3/128
            hx,hy=head['x']*3,head['y']*3
            head_boxes.append((hx+a*scale,hy+b*scale,hx+c*scale,hy+d*scale))
        # ROUND-11B's H-rest rule needs short end caps as well as stems. They
        # are geometry evidence only; never invent a rest count without digits.
        short_vertical=cv2.morphologyEx(binary[top:bottom,left:right],cv2.MORPH_OPEN,
                                         np.ones((max(3,int(gap*.7)),1),np.uint8))
        for x,y,w,h,area,component in _components(short_vertical):
            cy=top+y+(h-1)/2
            if w<gap*.3 and gap*.7<h<gap*2.2 and abs(cy-(staff['top']+staff['bottom'])/2)<gap*.3:
                cx=left+x+(w-1)/2
                lines.append(_line(cx/3,(top+y)/3,cx/3,(top+y+h-1)/3))
        boundaries = [staff['x0']]
        for x in _clusters(bar_xs, gap*.5):
            if x-boundaries[-1] > gap*3:
                boundaries.append(x)
        if staff['x1']-boundaries[-1] > gap*3:
            boundaries.append(staff['x1'])
        else:
            boundaries[-1] = staff['x1']
        staff['boundaries'] = boundaries
        # Volta brackets have a long horizontal and a downward hook. Pass
        # both strokes to the interpreter, which also requires an ending digit.
        for edge in boundaries[:-1]:
            x0 = max(left, round(edge-.65*gap))
            x1 = min(right, round(edge+1.5*gap))
            upper = max(top, round(staff['top']-10*gap))
            patch = binary[upper:round(staff['top']-2*gap), x0:x1]
            if patch.size == 0:
                continue
            hooks = cv2.morphologyEx(patch, cv2.MORPH_OPEN,
                                     np.ones((max(3,round(.8*gap)),1),np.uint8))
            for x,y,w,h,_,_ in _components(hooks):
                if w > .3*gap or not .8*gap <= h <= 3.6*gap:
                    continue
                cx, cy = x0+x, upper+y
                span = binary[max(0,cy-2):cy+3,cx:min(right,round(cx+4.5*gap))]
                if span.shape[1] < 4*gap or np.mean(np.any(span,axis=0)) < .93:
                    continue
                if np.mean(span>0) > .72:
                    continue
                lines.append(dict(_line(cx/3,cy/3,(cx+span.shape[1])/3,cy/3),scan_volta=True))
                lines.append(_line(cx/3,cy/3,cx/3,(cy+h)/3))
        for a, b in zip(boundaries, boundaries[1:]):
            for row in range(5):
                y = (staff['top']+gap*row)/3
                lines.append(_line(a/3, y, b/3, y))
        # Remove narrow stems, preserving lateral notehead ink at the junction.
        lateral = cv2.morphologyEx(roi, cv2.MORPH_OPEN, np.ones((1, max(3, int(gap*.35))), np.uint8))
        clean = (roi & cv2.bitwise_not(vertical)) | (lateral & vertical)
        # Thick, nearly horizontal connected strips are beam candidates. Thin
        # sloped ties remain unresolved instead of becoming an extra beam.
        beam_mask = cv2.morphologyEx(binary[top:bottom,left:right], cv2.MORPH_OPEN,
                                     np.ones((max(2, int(gap*.22)), max(3, int(gap*.9))), np.uint8))
        for x, y, w, h, area, component in _components(beam_mask):
            if w < gap*1.55 or h > gap*3 or not gap*.32 < area/w < gap*.93:
                continue
            if not any(min(abs(l['x0']*3-left-x),abs(l['x0']*3-left-x-w))<gap*.65 and
                       min(abs(l['top']*3-top-y),abs(l['bottom']*3-top-y-h)) < gap*2
                       for l in lines[line_start:] if l['height'] > gap*.55):
                continue
            yy, xx = np.nonzero(component)
            fit = np.polyfit(xx, yy, 1) if len(set(xx)) > 1 else [0, h/2]
            half = max(1, area/w/2)
            points = [(left+x, top+y+fit[1]-half), (left+x+w, top+y+fit[0]*w+fit[1]-half),
                      (left+x+w, top+y+fit[0]*w+fit[1]+half), (left+x, top+y+fit[1]+half)]
            curves.append(dict(**_line((left+x)/3, (top+y)/3, (left+x+w)/3, (top+y+h)/3),
                               fill=True, pts=[(a/3, b/3) for a, b in points], path=[]))
            clean[y:y+h, x:x+w][component > 0] = 0
        # Only an unexplained stem suggests that a rejected fragment may
        # represent a missing rhythmic column.
        unused_stems = [l for l in lines[line_start:] if l['height']*3 > gap*1.8
                        and not any(min(abs(l['x0']*3-a), abs(l['x0']*3-c)) < .65*gap
                                    and l['top']*3-gap*.5 < (b+d)/2 < l['bottom']*3+gap*.5
                                    for a,b,c,d in head_boxes)
                        and not any(abs(l['x0']*3-x)<gap*.5 for x in boundaries)]
        for x, y, w, h, area, component in _components(clean):
            px, py = left+x, top+y
            cy = py+h/2
            if px<staff['clef_right'] and staff['top']+gap*.7<cy<staff['bottom']-gap*.7:
                continue
            if w > gap*4 or h > gap*6 or area < max(2, gap*(.8 if printed_layout else .25)):
                continue
            note_zone = staff['top']-gap*2 <= cy <= staff['bottom']+gap*1.8
            if printed_layout and not note_zone:
                continue
            allowed = (HEADS | set(RESTS) | set(FLAGS) | {0xE1E7, 0xE044, 0xE500, 0xE501, 0xE502,
                       0xE5E5, 0xE5E7, 0xE4A0, 0xE4A1, 0xE0F5, 0xE0F6, 0xE069} |
                       set(range(0xE080, 0xE08A))) if note_zone else (KNOWN-HEADS-set(RESTS)) | set(map(ord, '0123456789=Hh.ROpenClosridecymDSFato,'))
            if h < gap*1.3:
                allowed -= set(range(0xE080, 0xE08A))
            if not (.6 < w/h < 1.7 and max(w, h) < gap*.65):
                allowed -= {0xE044, 0xE1E7}
            if h > gap*.65 or w < gap*.75:
                allowed -= {0xE4E3, 0xE4E4}
            attached_box = any(min(abs(l['x0']*3-px), abs(l['x0']*3-(px+w))) < gap*.7
                               and l['top']*3-gap*.6 <= cy <= l['bottom']*3+gap*.6
                               for l in lines[line_start:] if l['height'] > gap/3)
            if note_zone and gap*.65 < w < gap*1.8 and gap*.5 < h < gap*1.6 and attached_box:
                allowed = HEADS
            elif py < staff['top']-gap*2.5:
                allowed = set(map(ord, '0123456789=Hh.ROpenClosridecymDSFato,')) | {0xECA5,0xE5E5,0xE5E7,0xE045,0xE046,0xE047,0xE048} | set(range(0xE080,0xE08A))
            # Share ROUND-11B's angular-X / rhythmic-slash topology rule on
            # a simplified pixel contour. No private path enters the dictionary.
            if note_zone and attached_box and gap*.5<w<gap*1.8 and gap*.8<h<gap*2.1:
                from .outline_printer import geometric_glyph
                contours,_=cv2.findContours(component,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
                if len(contours)==1:
                    polygon=cv2.approxPolyDP(contours[0],gap*.045,True)[:,0].astype(float)
                    path=[('m',tuple(polygon[0])),*[('l',tuple(p)) for p in polygon[1:]],('h',)]
                    geometric=geometric_glyph(path,dict(parts=1,span=np.array([w,h]),ratio=w/h),gap)
                    if geometric and not any(abs(s['x']*3-px)<gap*.9 and abs(s['y']*3-cy)<gap*.8 for s in matched_heads):
                        symbols.append(dict(code=geometric[1]['code'],x=px/3,y=cy/3,width=w/3,size=gap*4/3,scan_error=.03))
                        continue
            match = _classify(component, gap, allowed)
            # A residual can hide a head only if it resembles a head in size,
            # touches a stem, and has no whole-head match in that column.
            possible_head = (note_zone and cy <= staff['bottom']+gap and attached_box and .6*gap < w < 1.8*gap
                             and .5*gap < h < 1.6*gap and px > staff['clef_right']+gap
                             and any(min(abs(l['x0']*3-px),abs(l['x0']*3-px-w)) < .6*gap
                                     and min(abs(l['top']*3-cy),abs(l['bottom']*3-cy)) < .7*gap
                                     for l in unused_stems)
                             and not any(abs(hx-px)<gap and abs((hy+ey)/2-cy)<gap
                                         for hx,hy,_,ey in head_boxes))
            if match is None or match[0] > .43:
                if not possible_head:continue
                unresolved.append(dict(x=px/3, y=py/3, width=w/3, height=h/3,
                                       reason='대조되지 않은 사진 기호'))
                continue
            error, item, size = match
            # Cutting staff lines or text leaves angle-shaped fragments. Read
            # these marks from isolated original ink in scan_marks instead.
            if item['code'] in (0xE4A0,0xE4A1,0xE4AC,0xE4AD):
                continue
            if item['code'] in (0xE045,0xE046,0xE047,0xE048) and error>.24:
                unresolved.append(dict(x=px/3,y=py/3,reason='반복·이동 기호를 확인해 주세요'))
                continue
            if item['code'] in HEADS and error > .24:
                if not possible_head:continue
                unresolved.append(dict(x=px/3,y=py/3,reason='잘린 머리 모양을 확인해 주세요',
                                       proposed=hex(item['code']),error=error))
                continue
            if item['code'] in RESTS and (error>.32 or not gap*3.2<size<gap*5):
                if abs(cy-staff['top']-gap*2)>gap or not gap<w+h<gap*4:continue
                unresolved.append(dict(x=px/3,y=py/3,reason='쉼표 모양과 크기를 확인해 주세요',proposed=hex(item['code']),error=error))
                continue
            if item['code'] in (0xE5E5,0xE5E7):
                above=any(abs(head['x']*3-px)<gap*.8 and gap*2<head['y']*3-(py+h)<gap*7
                          for head in matched_heads if head['code']==0xE0A9)
                if not (above and .65<w/h<1.4 and gap*.6<h<gap*1.4 and error<.32):
                    continue
            # Cutting a crossed head can leave a rest-shaped fragment. A
            # confident whole-head match already explains those same pixels.
            if item['code'] not in HEADS:
                covered=False
                for hx0,hy0,hx1,hy1 in head_boxes:
                    overlap=max(0,min(px+w,hx1)-max(px,hx0))*max(0,min(py+h,hy1)-max(py,hy0))
                    if overlap>w*h*.45:covered=True;break
                if covered:continue
            x0, y0, x1, y1 = item['bbox']
            # Estimate glyph origin from its ink bearings. Heads use staff
            # pitch snapping only inside a quarter staff-step tolerance.
            gx, gy = px-x0*size/128, py-y0*size/128
            if item['code'] in HEADS:
                if any(abs(s['x']*3-gx)<gap*.9 and abs(s['y']*3-gy)<gap*.8 for s in matched_heads):
                    continue
                step = round((gy-staff['top'])/(gap/2))
                snap = staff['top']+step*gap/2
                if abs(snap-gy) < gap*.28:
                    gy = snap
                # A short fragment of a beam or title is not a notehead.
                attached = any(min(abs(l['x0']*3-gx), abs(l['x0']*3-(gx+item['width']*size/128))) < gap*.7
                               and l['top']*3-gap*.6 <= gy <= l['bottom']*3+gap*.6 for l in lines[line_start:] if l['height'] > gap/3)
                if not attached and item['code'] not in (0xE0A2, 0xE0A3):
                    if possible_head:
                        unresolved.append(dict(x=px/3, y=py/3, reason='기둥 연결을 확인해 주세요'))
                    continue
            if 0xE080<=item['code']<=0xE089 and py<staff['top']-gap*2.5:
                chars.append(dict(text=str(item['code']-0xE080),x0=gx/3,x1=(px+w)/3,top=py/3,
                                  bottom=(py+h)/3,size=size/3,width=w/3,matrix=[1,0,0,1,gx/3,gy/3],fontname='Scan-Bravura'))
            elif item['music']:
                symbols.append(dict(code=item['code'], x=gx/3, y=gy/3, size=size/3,
                                    width=item['width']*size/128/3, scan_error=error))
            else:
                chars.append(dict(text=chr(item['code']), x0=gx/3, x1=(px+w)/3, top=py/3,
                                  bottom=(py+h)/3, size=size/3, width=w/3,
                                  matrix=[1, 0, 0, 1, gx/3, gy/3], fontname='Scan-Tinos'))
            if error > .24 and item['code'] in RESTS and note_zone:
                unresolved.append(dict(x=px/3, y=py/3, reason='사진 기호 모양을 확인해 주세요',
                                       proposed=hex(item['code']), error=error))
    # Repeat dots require both members of the conventional pair *at* a bar
    # boundary. Specks from a removed stem cannot invent playback repeats.
    filtered = []
    for symbol in symbols:
        if symbol['code'] in FLAGS:
            down = symbol['code'] % 2 == 1
            gap = symbol['size']/4
            if not any(l['height']>gap*1.6 and abs(l['x0']-symbol['x'])<gap*.5
                       and abs(l['bottom' if down else 'top']-symbol['y'])<gap*.65 for l in lines):
                continue
        if symbol['code'] in (0xE040, 0xE041):
            continue
        if symbol['code'] in (0xE044, 0xE1E7):
            continue
        if 0xE080 <= symbol['code'] <= 0xE089:
            continue
        filtered.append(symbol)
    # Read paired repeat dots directly at their two conventional staff spaces.
    for staff in systems:
        g = staff['space']
        # Read dots on the original ink. Subtracting a stem or beam first
        # makes tiny detached pieces indistinguishable from augmentation dots.
        y0 = max(0, round(staff['top']-g*2))
        x0 = int(staff['x0'])
        ink = binary[y0:round(staff['bottom']+g*2), x0:int(staff['x1'])+1]
        owners = [s for s in filtered if s['code'] in HEADS | set(RESTS)
                  and y0 <= s['y']*3 < y0+ink.shape[0]]
        for x,y,w,h,area,_ in _components(ink):
            if not (.18*g <= w <= .59*g and .18*g <= h <= .59*g and .65 <= w/h <= 1.55 and area >= w*h*.56):
                continue
            gx,gy = x0+x, y0+y+(h-1)/2
            if any(.92*g < gx-owner['x']*3 < 2.7*g and abs(gy-owner['y']*3)<.65*g for owner in owners):
                filtered.append(dict(code=0xE1E7, x=gx/3, y=gy/3, width=w/3, size=g*4/3))
        dots = []
        for x, y, w, h, area, component in _components(without_staff[
                max(0, int(staff['top']+g)):int(staff['bottom']-g*.5),
                int(staff['x0']):int(staff['x1'])+1]):
            px = x+staff['x0']
            py = y+max(0, int(staff['top']+g))
            if g*.15 < w < g*.65 and g*.15 < h < g*.65 and .6 < w/h < 1.6:
                if min(abs(px-b) for b in staff['boundaries']) < g*1.3:
                    dots.append((px, py+h/2, w))
        for x, y, w in dots:
            if any(abs(x-a) < g*.3 and abs(abs(y-b)-g) < g*.25 for a, b, _ in dots):
                filtered.append(dict(code=0xE044, x=x/3, y=y/3, width=w/3, size=g*4/3))
    filtered = [s for s in filtered if s['code']!=0xECA5]
    for staff in systems:
        _tempo(binary, staff, filtered, chars)
    for staff in systems:
        _time_signature(binary, staff, filtered,.75 if printed_layout else .76,1.8 if printed_layout else .8)
        for boundary in staff['boundaries'][1:-1]:
            _time_signature(binary,dict(staff,x0=boundary),filtered,.82,1.0,interior=True)
    return filtered, chars, lines, curves, unresolved


@lru_cache(maxsize=64)
def _meter_masks(gap):
    height, width = round(gap*4)+1, round(gap*1.9)
    valid_rows = np.ones((height, width), bool)
    for line in range(5):
        y = round(line*gap)
        valid_rows[max(0,y-2):y+3] = False
    patterns = []
    for family in ('Bravura.otf', 'Leland.otf'):
        font = ImageFont.truetype(str(FONTS/family), round(gap*4))
        for digit in range(1, 10):
            pair = []
            for baseline in (gap, 3*gap):
                image = Image.new('L', (width, height))
                ImageDraw.Draw(image).text((0, baseline), chr(0xE080+digit),
                                           font=font, anchor='ls', fill=255)
                pair.append((np.asarray(image) > 100) & valid_rows)
            patterns.append(pair)
    return valid_rows, patterns


def _meter_fit(binary, staff, minimum_mean, preceding_limit, interior):
    """Require aligned digits and compare both engraving families at the same scale."""
    gap = staff['space']
    valid_rows, patterns = _meter_masks(round(gap, 2))
    height, width = valid_rows.shape
    top = round(staff['top'])
    if top < 0 or top+height > binary.shape[0]:
        return
    start = max(4, round(staff['x0']+gap*(.15 if interior else 1.2)))
    stop = min(binary.shape[1]-width,round(staff['x0']+gap*(4 if interior else 7)))
    if stop <= start:
        return
    # Slide all digit masks over the staff once. F1 uses the same staff-line
    # exclusions in the observation and template.
    ink = np.float32(binary[top:top+height,start:stop+width-1]>0)
    preceding = np.float32(binary[top:top+height,start-4:stop-1]>0)
    clear = cv2.matchTemplate(preceding,valid_rows[:,:4].astype(np.float32),cv2.TM_CCORR)[0] <= gap*preceding_limit+.01
    ranked = []
    for part in (0,1):
        valid = valid_rows.copy()
        valid[np.arange(height)>=gap*2 if part==0 else np.arange(height)<gap*2] = False
        counts = cv2.matchTemplate(ink,valid.astype(np.float32),cv2.TM_CCORR)[0]
        fits = []
        for upper,lower in patterns:
            pattern = np.float32((upper,lower)[part] & valid)
            overlap = cv2.matchTemplate(ink,pattern,cv2.TM_CCORR)[0]
            fits.append(2*overlap/(counts+pattern.sum()+1e-6))
        fits = np.array(fits)
        ranked.append((fits.max(axis=0),1+fits.argmax(axis=0)%9))
    (up,ud),(down,dd) = ranked
    valid = clear & (np.minimum(up,down)>= (.78 if interior else .70)) & ((up+down)>=2*minimum_mean)
    candidates = [(float(up[n]+down[n]),int(n)+start,int(ud[n]),int(dd[n])) for n in np.flatnonzero(valid)]
    if not candidates:
        return
    quality, x, upper, lower = max(candidates)
    if lower not in (1, 2, 4, 8):
        return
    return quality, x, upper, lower


def _time_signature(binary, staff, symbols, minimum_mean=.76, preceding_limit=.8, interior=False):
    fits = []
    for phase in (0, 1, -1, 2, -2):
        # A paired reading seeds refinement. At an interior boundary require
        # initial evidence before trying additional raster phases.
        result = _meter_fit(binary, dict(staff, top=staff['top']+phase),
                            minimum_mean-.035, preceding_limit, interior)
        if result is not None:
            fits.append(result)
        if interior and phase == 0 and not fits:
            break
    if not fits:
        return
    quality, x, upper, lower = max(fits)
    if quality < 2*minimum_mean:
        return
    gap = staff['space']
    for digit, y in [(upper, staff['top']+gap), (lower, staff['top']+gap*3)]:
        symbols.append(dict(code=0xE080+digit, x=x/3, y=y/3, width=gap/3, size=gap*4/3))



def _tempo(binary, staff, symbols, chars):
    """Find two '=' strokes and their contiguous digits above a system."""
    g = staff['space']
    top = max(0, int(staff['top']-g*12))
    bottom = max(top, int(staff['top']-g*1.7))
    left, right = max(0,int(staff['x0']-4*g)), int(staff['x1'])
    components = list(_components(binary[top:bottom, left:right]))
    strokes = [(x, y, w, h) for x, y, w, h, _, _ in components if g*.6 < w < g*2 and h < g*.5 and w/h > 2.5]
    for x, y, w, h in strokes:
        partners = [(a, b, c, d) for a, b, c, d in strokes
                    if abs(a-x) < g*.2 and abs(c-w) < g*.25 and g*.15 < b-y < g*.8]
        if not partners:
            continue
        _, y2, _, h2 = partners[0]
        centre = (y+y2+h2)/2
        digits = []
        for a, b, c, d, area, mask in components:
            if not (x+w < a < x+w+g*6 and abs(b+d/2-centre) < g*.7 and g*.7 < d < g*2.4):
                continue
            match = _digit(mask, g)
            if match and match[0] < .40:
                digits.append((a, b, c, d, chr(match[1]['code'])))
        digits.sort()
        for i,(first,next_digit) in enumerate(zip(digits,digits[1:]),1):
            if next_digit[0]-first[0]-first[2]>g*.7:
                digits=digits[:i]
                break
        if not 2 <= len(digits) <= 3 or digits[0][0]-x-w > g:
            continue
        value = int(''.join(d[4] for d in digits))
        if not 20 <= value <= 400:
            continue
        baseline = top+max(b+d for _, b, _, d, _ in digits)
        # The explicit '=' and digits carry the tempo evidence; do not use
        # filename, metadata or a reference BPM to fill in a missing number.
        symbols.append(dict(code=0xECA5, x=(left+x-g)/3, y=baseline/3, width=g/3, size=g*4/3))
        chars[:] = [c for c in chars if not ((left+x-g)/3 <= c['x0'] <= (left+digits[-1][0]+digits[-1][2]+g)/3
                                             and abs(c['matrix'][5]-baseline/3) < g/3)]
        for a, text in [(x, '=')]+[(a, text) for a, _, _, _, text in digits]:
            chars.append(dict(text=text, x0=(left+a)/3, x1=(left+a+g)/3,
                              top=(baseline-g*1.5)/3, bottom=baseline/3, size=g*2.7/3,
                              width=g/3, matrix=[1, 0, 0, 1, (left+a)/3, baseline/3], fontname='Scan-Tinos'))


class ScanPage:
    """pdfplumber-like page exposing reconstructed geometry, never PDF text."""
    scan_geometry = True
    def __init__(self, page, source, printed_layout=False):
        import pypdfium2
        started = time.perf_counter()
        with pypdfium2.PdfDocument(source) as document:
            raster_page = document[page.page_number-1]
            scale = min(PIXELS_PER_POINT, math.sqrt(MAX_PIXELS/(page.width*page.height)))
            bitmap = raster_page.render(scale=scale)
            gray = np.asarray(bitmap.to_pil().convert('L')).copy()
            bitmap.close()
            raster_page.close()
        rendered = time.perf_counter()
        binary, matrix, info = rectify(gray)
        systems, horizontal = staff_systems(binary)
        if not systems:
            raise UnsupportedPDF('이 PDF는 자동으로 읽을 수 없어요. 스캔 사진에서 오선을 찾지 못했어요. 밝고 선명하게 다시 스캔해 주세요')
        self.page_number = page.page_number
        from .scan_printed import has_long_rest, flatten
        self.printed_layout=printed_layout or has_long_rest(binary,systems)
        self.displacement=None
        if self.printed_layout:
            binary,self.displacement=flatten(binary,systems)
            systems,horizontal=staff_systems(binary)
        rectified = time.perf_counter()
        # Measure edge strength on the grayscale staff before thresholding.
        # A blurred stem can disappear completely from the binary geometry.
        gray_rect = cv2.warpPerspective(gray, matrix, binary.shape[::-1], borderValue=255)
        gradient = cv2.magnitude(cv2.Sobel(gray_rect,cv2.CV_32F,1,0),
                                 cv2.Sobel(gray_rect,cv2.CV_32F,0,1))
        edges = cv2.Canny(gray_rect,60,180)
        self.soft_bars = []
        self._beam_counts = {}
        self.binary = binary
        self.width, self.height = binary.shape[1]/3, binary.shape[0]/3
        self.symbols, self.chars, self.lines, self.curves, self.unresolved = _extract(binary, systems, horizontal,self.printed_layout)
        for staff in systems:
            a,b = round(staff['top']),round(staff['bottom'])+1
            for left,right in zip(staff['boundaries'],staff['boundaries'][1:]):
                x0,x1 = round(left),round(right)
                samples = gradient[a:b,x0:x1][edges[a:b,x0:x1]>0]
                if len(samples) and np.median(samples)<340:
                    self.soft_bars.append(((left+right)/6,(a+b)/6))
        from .scan_printed import silence, matched_rests, ties
        self.multi_rests,whole=silence(binary,systems,music_digits=not self.printed_layout)
        if self.printed_layout:
            from .scan_printed import clean_symbols
            self.symbols=clean_symbols(self.symbols,self.lines,systems)
        matched=matched_rests(binary,systems,self.symbols)
        self.symbols=[s for s in self.symbols if s['code'] not in RESTS or not any(
            abs(s['x']-r['x'])<r['size']*.25 and abs(s['y']-r['y'])<r['size']*.5 for r in matched)]+matched
        from .scan_printed import hat_controls
        self.symbols = [s for s in self.symbols if s['code'] not in (0xE5E5,0xE5E7)]
        self.symbols.extend(hat_controls(binary,systems,self.symbols))
        if self.printed_layout:
            for rest in whole:
                staff=min(systems,key=lambda s:abs(s['top']/3-rest['y']))
                boundaries=staff['boundaries']
                interval=next(((a/3,b/3) for a,b in zip(boundaries,boundaries[1:]) if a<=rest['x']*3<b),None)
                if interval and not .25<(rest['x']-interval[0])/(interval[1]-interval[0])<.75:continue
                if interval and any(s['code'] in HEADS and interval[0]<s['x']<interval[1] and staff['top']-staff['space']*3<s['y']*3<staff['bottom']+staff['space']*2 for s in self.symbols):continue
                if not any(s['code']==rest['code'] and abs(s['x']-rest['x'])<2 for s in self.symbols):self.symbols.append(rest)
        from .scan_marks import accents
        for mark in accents(binary,systems,self.symbols):
            if not any(s['code'] in (0xE4A0,0xE4A1) and abs(s['x']-mark['x'])<mark['width']/2
                       and abs(s['y']-mark['y'])<mark['width']/2 for s in self.symbols):
                self.symbols.append(mark)
        self.curves.extend(ties(binary,systems,self.symbols))
        for symbol in self.symbols:
            if symbol['code'] in HEADS:symbol['printer']=True
            if symbol.get('oblique'):
                symbol['head_shape'] = 'wavy_diamond'
        extracted = time.perf_counter()
        for symbol in self.symbols:
            # A geometric detection without a template score stays provisional.
            symbol["scan_confidence"] = max(0., 1.-symbol.get("scan_error", .5))
        from .scan_marks import navigation, sticking
        self.sticking = sticking(binary,systems,self.symbols)
        self.labels=_labels(binary,systems,self.printed_layout)
        self.labels.extend(navigation(binary,systems,self.symbols))
        from .scan_tempo import tempo_directions
        self.tempo_directions = tempo_directions(binary,systems)
        # Match ordinary labels on a shared baseline, not per-letter ink tops.
        rows=[]
        for char in sorted(self.chars,key=lambda c:c['matrix'][5]):
            baseline=char['matrix'][5]
            if rows and abs(baseline-rows[-1][0])<1.2:rows[-1][1].append(char)
            else:rows.append((baseline,[char]))
        for baseline,members in rows:
            top=min(c['top'] for c in members);bottom=max(c['bottom'] for c in members)
            for char in members:char['top']=top;char['bottom']=bottom
            hats=sorted([c for c in members if c['text']=='H'],key=lambda c:c['x0'])
            for a,b in zip(hats,hats[1:]):
                if 0<b['x0']-a['x0']<max(a['size'],b['size']):
                    dot=dict(a,text='.',x0=(a['x1']+b['x0'])/2,x1=(a['x1']+b['x0'])/2,width=0)
                    self.chars.append(dot)
        self.rects = []
        self.systems = systems
        for char in self.chars:
            # Existing interpreter uses a PDF bottom-up text baseline.
            char['matrix'][5] = self.height-char['matrix'][5]
        self.inverse = np.linalg.inv(matrix)
        self.render_scale = scale
        self.original_width, self.original_height = page.width, page.height
        self.diagnostics = dict(**info, systems=len(systems), measures=sum(len(s['boundaries'])-1 for s in systems),
                                symbols=len(self.symbols), unresolved=len(self.unresolved),
                                seconds=time.perf_counter()-started, pixels=list(gray.shape[::-1]))
        self.diagnostics["stages"] = dict(render=rendered-started, paper_staff=rectified-rendered,
                                          glyphs=extracted-rectified, labels=time.perf_counter()-extracted)
        self.diagnostics['printed_layout']=self.printed_layout

    def beam_count(self, stem, space, heads):
        """Count thick strips at a stem end, before staff/stem subtraction.

        Sample away from the stem so its vertical ink cannot join multiple
        beams into one component. Require a span wider than a notehead.
        """
        from .scan_printed import beam_count
        key = (stem['x0'], stem['top'], stem['bottom'], space, tuple(h['y'] for h in heads))
        if key not in self._beam_counts:
            count = beam_count(self.binary, stem, space, heads)
            from .importer import _beam_count
            spans = []
            _beam_count(self, stem, space, spans)
            head_y = np.mean([h['y'] for h in heads])
            tip = max((stem['top'],stem['bottom']),key=lambda y:abs(y-head_y))
            toward_head = 1 if head_y>tip else -1
            offsets = sorted((y-tip)*toward_head/space for _,_,y in spans)
            stack = []
            for offset in offsets:
                if not stack and -.25 < offset < .55:
                    stack.append(offset)
                elif stack and .56 < offset-stack[-1] < 1.01:
                    stack.append(offset)
            self._beam_counts[key] = min(3,max(count,len(stack)))
        return self._beam_counts[key]

    def courtesy_meters(self, staffs):
        """A narrow trailing staff fragment can hold the next system's meter."""
        last = {staff['top']: staff for staff in staffs}
        result = {}
        for staff in last.values():
            gap = staff['space']
            digits = [g for g in self.symbols if 0xE081 <= g['code'] <= 0xE089
                      and staff['x1'] <= g['x'] < staff['x1']+5*gap
                      and staff['top'] < g['y'] < staff['bottom']]
            if len(digits) == 2:
                upper, lower = sorted(digits, key=lambda g:g['y'])
                if upper['x'] == lower['x'] and abs(lower['y']-upper['y']-2*gap) < .35*gap:
                    result[staff['top'],staff['x1']] = f"{upper['code']-0xE080}/{lower['code']-0xE080}"
        return result

    def hat_directions(self,staff):
        return sorted({(c['anchor']/3,'open_hat' if c['word']=='Open' else 'closed_hat')
                       for c in self.labels if 'anchor' in c and staff['x0']<=c['anchor']/3<staff['x1']
                       and staff['top']-staff['space']*10<c['y']/3<staff['top']})

    def framed_direction(self,staff,anchor):
        """A box before the kit direction moves its text away from the downbeat."""
        g = staff['space']*3
        x0 = max(0,round(staff['x0']*3-g))
        x1 = round(anchor*3)
        if x1-x0 < 2*g:
            return False
        top = max(0,round(staff['top']*3-10*g))
        ink = self.binary[top:round(staff['top']*3-1.3*g),x0:x1]
        for x,y,w,h,_,mask in _components(ink):
            if not (2.5*g<w<18*g and 1.4*g<h<4.8*g and x1-x0-x-w<4*g):
                continue
            # Text and beams can supply one edge. A frame needs all four.
            pad = max(2,round(.20*g))
            if all(np.max(np.mean(edge>0,axis=axis))>.84 for edge,axis in
                   ((mask[:pad],1),(mask[-pad:],1),(mask[:,:pad],0),(mask[:,-pad:],0))):
                return True
        return False


    def label_text(self,staff):
        return ' '.join(('H.H '+c['word']) if c['word'].startswith(('Open','Clos')) else c['word']
                        for c in self.labels if staff['x0']<=c['x']/3<staff['x1']
                        and (abs(c['nav_staff']-staff['top']) < .4*staff['space'] if 'nav_staff' in c
                            else staff['top']-staff['space']*10<c['y']/3<staff['top']))

    def multi_rest_count(self,staff):
        for rest in getattr(self,'multi_rests',[]):
            if abs(rest['top']-staff['top'])<staff['space']*.3 and staff['x0']<rest['x0']<rest['x1']<staff['x1']:
                return rest['count']
        return None

    def finish_bar(self, bar):
        bar['scan_geometry']=True
        if bar.get('repeat_previous') and sum(r['heads']>0 for r in bar['rhythm'])>=2:
            # A whole-measure repeat would overwrite independently printed
            # rhythmic columns, including their source positions.
            del bar['repeat_previous']
            bar['review'].append(dict(reason='반복 기호 후보와 인쇄된 음표가 겹쳐요. 마디를 확인해 주세요',
                                      source='scan'))
        from collections import Counter
        claims = Counter(tuple(h['source_xy']) for h in [*bar['hits'],*bar.get('tie_continuations',[])])
        positions = Counter((h['voice'],h['source_step'],h['nominal_start'])
                            for h in [*bar['hits'],*bar.get('tie_continuations',[])]
                            if 'nominal_start' in h)
        if any(count>1 for count in positions.values()):
            bar['review'].append(dict(reason='같은 성부의 한 위치에 겹친 음표 머리를 확인해 주세요',source='scan'))
        claims.update(tuple(g['source_xy']) for h in bar['hits'] for g in h.get('graces',[]))
        _, staff_top, _, staff_bottom = bar['staff_rect']
        space = (staff_bottom-staff_top)/4
        from .scan_marks import stem_slashes
        stem_slashes(self.binary, bar, space)
        local_heads = [s for s in bar['symbols'] if s['code'] in HEADS
                       and staff_top-3*space <= s['y'] <= staff_bottom+3*space]
        for system,label,x,y in self.sticking:
            if abs(system-staff_top)>.4*space or not bar['staff_rect'][0]<=x<bar['staff_rect'][2]:
                continue
            owners = [h for h in bar['hits'] if h['instrument'] not in ('kick','pedal_hat')
                      and abs(h['source_xy'][0]+.5*space-x)<space]
            if owners:
                h = min(owners,key=lambda h:(abs(h['source_xy'][0]+.5*space-x),h['source_xy'][1]))
                if 'nominal_start' in h:
                    bar.setdefault('hand_directions',[]).append(dict(text=label,nominal=h['nominal_start'],
                        step=h['source_step'],voice=h['voice'],xy=[x,y]))
            else:
                bar['review'].append(dict(reason='손순서 글자에 대응하는 음표 열을 확인해 주세요',x=x))
        unclaimed = [s for s in local_heads if claims[s['x'],s['y']]!=1]
        if unclaimed:
            bar['review'].append(dict(reason='사용 횟수가 하나가 아닌 음표 머리를 확인해 주세요',
                                      source='scan',xy=[[s['x'],s['y']] for s in unclaimed]))
        ambiguous=[s for s in local_heads if s.get('ambiguous_head') and not s.get('ring_evidence')]
        if ambiguous:
            bar['review'].append(dict(reason='머리 모양 후보가 비슷해요. 원 테두리와 대각선 획을 확인해 주세요',
                                      source='scan',xy=[[s['x'],s['y']] for s in ambiguous]))
        # Two otherwise complete voices can balance with the wrong subdivision.
        # Check independently printed columns, including the last kick after a dotted rest.
        columns = [(r['x'],r['position'],r['voice']) for r in bar['rhythm']
                   if r.get('stem') and r['heads'] and 'voice' in r]
        for x, onset, voice in columns:
            other = [(xx, beat) for xx, beat, v in columns if v != voice]
            if (any(abs(xx-x) < .45*space and beat != onset for xx, beat in other)
                    and any(abs(xx-x) > 1.5*space and beat == onset for xx, beat in other)):
                bar['review'].append(dict(reason='두 성부의 음표 열과 타격 시점이 달라요',x=x))
                break
        if not bar['duration_valid']:
            bar['review'].append(dict(reason='박자표와 성부 길이를 대조해 주세요',source='scan',
                                      durations=bar.get('voice_durations',{})))
        rect = bar['source_rect']
        if any(h.get('graces') and any(not g.get('slashed') for g in h['graces']) for h in bar['hits']):
            bar['review'].append(dict(reason='꾸밈음의 빗금과 음가를 확인해 주세요', source='scan'))
        if any(rect[0] <= x < rect[2] and bar['staff_rect'][1] <= y <= bar['staff_rect'][3]
               for x,y in self.soft_bars):
            bar['review'].append(dict(reason='오선의 획 경계가 흐려 박과 기호를 대조해 주세요',source='scan'))
        for item in self.unresolved:
            if rect[0] <= item['x'] < rect[2] and rect[1] <= item['y'] <= rect[3]:
                # When both voices close, isolated rest fragments have no
                # rhythmic deficit to explain.
                if item.get('source') == 'scan-head':
                    if any(abs(s['y']-item['y']) < .75*space and
                           s['x']-.55*space < item['x'] < s['x']+s['width'] for s in local_heads):
                        continue
                    if any(r.get('source') == 'scan-head' for r in bar['review']):
                        continue
                if bar['duration_valid'] and item.get('proposed') and int(item['proposed'],16) in RESTS:
                    continue
                if item['reason'] in ('대조되지 않은 사진 기호','잘린 머리 모양을 확인해 주세요'):
                    g = (bar['staff_rect'][3]-bar['staff_rect'][1])/4
                    if any(r['code'] in RESTS and abs(r['x']-item['x'])<g
                           and abs(r['y']-item['y'])<2*g for r in bar['symbols']):
                        continue
                    if any(r['x0']-g < item['x'] < r['x1']+g and abs(item['y']-r['top']-2*g)<g
                           for r in self.multi_rests):
                        continue
                bar['review'].append(item)
        x0, y0, x1, y1 = rect
        points = np.float32([[[x0*3, y0*3], [x1*3, y0*3], [x1*3, y1*3], [x0*3, y1*3]]])
        if self.displacement is not None:
            for point in points[0]:
                x,y=np.round(point).astype(int)
                point[1]+=self.displacement[np.clip(y,0,self.displacement.shape[0]-1),np.clip(x,0,self.displacement.shape[1]-1)]
        original = cv2.perspectiveTransform(points, self.inverse)[0]/self.render_scale
        bar['scan_rect'] = rect
        bar['source_quad'] = original.tolist()
        bar['source_rect'] = [max(0., float(original[:, 0].min())), max(0., float(original[:, 1].min())),
                              min(self.original_width, float(original[:, 0].max())),
                              min(self.original_height, float(original[:, 1].max()))]


def adapt_page(page, source, printed_layout=False):
    """Only image-only pages enter this adapter; preserve text/outline behavior."""
    if page.chars or not page.images:
        return page
    # A small header picture is not a photographed score.
    area = sum(image['width']*image['height'] for image in page.images)
    if area < page.width*page.height*.35:
        return page
    return ScanPage(page, source,printed_layout=printed_layout)
