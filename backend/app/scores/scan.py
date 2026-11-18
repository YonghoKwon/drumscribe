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
    row_count = np.count_nonzero(horizontal, axis=1)
    ys = _clusters(np.flatnonzero(row_count > w*.28))
    systems = []
    i = 0
    while i+4 < len(ys):
        five = ys[i:i+5]
        gaps = np.diff(five)
        gap = float(np.mean(gaps))
        if 4 < gap < 40 and np.max(np.abs(gaps-gap)) < max(1.8, gap*.16):
            xs = np.flatnonzero(np.count_nonzero(horizontal[max(0, int(five[0])-2):int(five[-1])+3], axis=0) >= 3)
            if len(xs):
                systems.append(dict(x0=float(xs[0]), x1=float(xs[-1]), top=five[0],
                                    bottom=five[0]+4*gap, space=gap, rows=five))
            i += 5
        else:
            i += 1
    return systems, horizontal


def _shape(mask):
    small = cv2.resize(np.float32(mask > 0), (32, 32), interpolation=cv2.INTER_AREA)
    return small


@lru_cache(maxsize=1)
def templates():
    catalog = []
    codes = sorted(KNOWN | {0xE0A2, 0xE0A3, 0xE0A4, 0xE0A9})
    for name, characters in [('Bravura.otf', ''.join(chr(c) for c in codes)),
                             ('Tinos-Regular.ttf', '0123456789=Hh.ROpenClosridecymDSFato,')]:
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


def _classify(mask, gap, allowed):
    h, w = mask.shape
    shape = _shape(mask)
    ranked = []
    for item in templates():
        if item['code'] not in allowed:
            continue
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


def _line(x0, top, x1, bottom):
    return dict(x0=float(x0), x1=float(x1), top=float(top), bottom=float(bottom),
                width=float(x1-x0), height=float(bottom-top))


def _components(mask):
    count, labels, stats, centres = cv2.connectedComponentsWithStats(mask, 8)
    for index in range(1, count):
        x, y, w, h, area = map(int, stats[index])
        if area >= 2:
            yield x, y, w, h, area, np.uint8(labels[y:y+h, x:x+w] == index)*255


@lru_cache(maxsize=2)
def _word_templates(printed_layout=False):
    """Whole conventional directions retain evidence lost by tiny letter cuts."""
    import json
    from .outline import contours
    data=json.loads((FONTS.parent/'data/outline-glyphs.json').read_text(encoding='utf-8'))['glyphs']
    result=[]
    for family in ('Tinos-Regular','Tinos-Bold','Tinos-Italic','Tinos-BoldItalic','Edwin'):
        letters={g['code']:g for g in data if g['family']==family}
        for word in ('Open','Close','Closed','Ride','H.H','H,H')+(('Hi-Hat',) if printed_layout else ()):
            paths=[];cursor=0
            for char in word:
                glyph=letters[ord(char)]
                paths.extend(contours([(op,*[((x+cursor)*128,-y*128) for x,y in ps]) for op,*ps in glyph['path']]))
                cursor+=glyph['advance']
            pts=np.concatenate(paths);lo=np.floor(pts.min(axis=0));hi=np.ceil(pts.max(axis=0))
            mask=np.zeros(tuple((hi-lo).astype(int)[::-1]),np.uint8)
            cv2.fillPoly(mask,[np.round(p-lo).astype(np.int32) for p in paths],255)
            result.append((word,mask))
    return result


def _labels(binary,systems,printed_layout=False):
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
        candidates=[]
        for word,mask in _word_templates(printed_layout):
            for factor in ((1.8,2.2,2.4,2.6,2.8,3.) if printed_layout else (1.2,1.4,1.6,1.8,2.)):
                scale=gap*factor/128
                w,h=max(2,round(mask.shape[1]*scale)),max(2,round(mask.shape[0]*scale))
                if h>=roi.shape[0] or w>=roi.shape[1]:continue
                template=cv2.resize(mask,(w,h),interpolation=cv2.INTER_AREA)
                for rx, ry, region in regions:
                    if h > region.shape[0] or w > region.shape[1]:
                        continue
                    response=cv2.matchTemplate(region,template,cv2.TM_CCOEFF_NORMED)
                    threshold=({'Ride':.70,'Closed':.56,'Hi-Hat':.65}.get(word,.74) if printed_layout else .74)
                    ys,xs=np.where((response>=threshold)&(response>=cv2.dilate(response,np.ones((3,5),np.uint8))-1e-6))
                    for x,y in zip(xs,ys):candidates.append(dict(word=word,x=left+rx+int(x),y=top+ry+int(y),width=w,height=h,quality=float(response[y,x])))
        kept=[]
        for item in sorted(candidates,key=lambda c:-c['quality']):
            if any(abs(c['x']-item['x'])<gap and abs(c['y']-item['y'])<gap for c in kept):continue
            kept.append(item)
        for item in kept:
            if item['word'].startswith(('Open','Clos')):
                if not any(c['word'] in (('H.H','H,H','Hi-Hat') if printed_layout else ('H.H','H,H')) and abs(c['y']-item['y'])<gap*.8
                           and abs(c['x']-item['x'])<gap*12 for c in kept):continue
            if item['word'] in ('H.H','H,H','Hi-Hat'):continue
            labels.append(item)
    return labels


def _matched_heads(binary, staff, stems, threshold=HEAD_SIMILARITY):
    """Match ink at staff pitches before destructive stem/beam removal.

    Staff rows are masked in both operands. A narrow stem may touch either
    side of a head, so connected-component size cannot determine its scale.
    No reference coordinates, filenames or score answers enter this detector.
    """
    gap=staff['space']; candidates=[]
    left,right=int(staff['x0']),int(staff['x1'])
    for item,stroke in [(t,s) for t in templates() for s in ((0,1) if t['code'] in (0xE0A9,0xE0B3) else (0,))]:
        if item['code'] not in (0xE0A3,0xE0A4,0xE0A9,0xE0B3):continue
        for factor in (.9,1.,1.1):
            size=gap*4*factor; scale=size/128
            a,b,c,d=item['bbox']
            width,height=max(2,round((c-a)*scale)),max(2,round((d-b)*scale))
            kernel=cv2.resize(item['shape'],(width,height),interpolation=cv2.INTER_LINEAR)
            # PDF rasterisation/JPEG thickens thin diagonals by about one
            # sample. Keep an OFL template, with an explicit stroke operation.
            if stroke:
                kernel=cv2.dilate(kernel,np.ones((2,2),np.uint8))
            steps=(-2,-1,0,3,9) if item['code']==0xE0A9 else (-3,-2,-1,0) if item['code']==0xE0B3 else (1,2,3,5,7)
            for step in steps:
                origin=staff['top']+step*gap/2
                y=round(origin+b*scale)
                if y<0 or y+height>=binary.shape[0]:continue
                # Permit small residual curvature and raster phase shifts.
                for offset in (-1,0,1):
                    top=y+offset
                    valid=np.ones_like(kernel,np.float32)
                    if item['code'] in (0xE0A9,0xE0B3):
                        edge=max(1,round(gap*.24))
                        valid[:,:edge]=0;valid[:,-edge:]=0
                    for row in staff['rows']:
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
                    peaks=np.flatnonzero((quality>=required)&(quality>=cv2.dilate(quality[None,:],np.ones((1,5),np.uint8))[0]-1e-6))
                    for x in peaks:
                        gx=left+x-a*scale; gy=origin+offset
                        attached=any(min(abs(s['x0']*3-gx),abs(s['x0']*3-(gx+item['width']*scale)))<gap*.45
                                     and s['top']*3-gap*.6<=gy<=s['bottom']*3+gap*.6
                                     and (threshold>=HEAD_SIMILARITY or item['code']!=0xE0A9 or s['top']*3+gap*1.5<gy) for s in stems)
                        if not attached and item['code'] not in (0xE0A2,0xE0A3):continue
                        candidates.append(dict(code=item['code'],x=gx/3,y=gy/3,width=item['width']*scale/3,
                                               size=size/3,scan_error=1-float(quality[x]),scan_detector='masked-template'))
    kept=[]
    for item in sorted(candidates,key=lambda s:s['scan_error']):
        if any(abs(s['x']-item['x'])<gap*.6/3 and abs(s['y']-item['y'])<gap*.65/3 for s in kept):continue
        kept.append(item)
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
        for x, y, w, h, area, component in vertical_components:
            if (x,y,w,h) in clefs:continue
            if w > gap*.55:
                continue
            cx = left+x+(w-1)/2
            y0, y1 = top+y, top+y+h-1
            lines.append(_line(cx/3, y0/3, cx/3, y1/3))
            if abs(y0-staff['top']) <= gap*.22 and abs(y1-staff['bottom']) <= gap*.22:
                bar_xs.append(cx)
        matched_heads=_matched_heads(binary,staff,[s for s in lines[line_start:] if s['height']>gap/3],.78 if printed_layout else HEAD_SIMILARITY)
        symbols.extend(matched_heads)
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
        for a, b in zip(boundaries, boundaries[1:]):
            for row in range(5):
                y = (staff['top']+gap*row)/3
                lines.append(_line(a/3, y, b/3, y))
        # Remove narrow stems, preserving lateral notehead ink at the junction.
        lateral = cv2.morphologyEx(roi, cv2.MORPH_OPEN, np.ones((1, max(3, int(gap*.35))), np.uint8))
        clean = (roi & cv2.bitwise_not(vertical)) | (lateral & vertical)
        # Thick, nearly horizontal connected strips are beam candidates. Thin
        # sloped ties remain unresolved instead of becoming an extra beam.
        beam_mask = cv2.morphologyEx(clean, cv2.MORPH_OPEN,
                                     np.ones((max(2, int(gap*.22)), max(3, int(gap*.9))), np.uint8))
        for x, y, w, h, area, component in _components(beam_mask):
            if w < gap*1.7 or h > gap*3:
                continue
            yy, xx = np.nonzero(component)
            fit = np.polyfit(xx, yy, 1) if len(set(xx)) > 1 else [0, h/2]
            half = max(1, area/w/2)
            points = [(left+x, top+y+fit[1]-half), (left+x+w, top+y+fit[0]*w+fit[1]-half),
                      (left+x+w, top+y+fit[0]*w+fit[1]+half), (left+x, top+y+fit[1]+half)]
            curves.append(dict(**_line((left+x)/3, (top+y)/3, (left+x+w)/3, (top+y+h)/3),
                               fill=True, pts=[(a/3, b/3) for a, b in points], path=[]))
            clean[y:y+h, x:x+w][component > 0] = 0
        for x, y, w, h, area, component in _components(clean):
            px, py = left+x, top+y
            cy = py+h/2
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
                allowed = set(map(ord, '0123456789=Hh.ROpenClosridecymDSFato,')) | {0xECA5,0xE5E5,0xE5E7} | set(range(0xE080,0xE08A))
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
            if match is None or match[0] > .43:
                unresolved.append(dict(x=px/3, y=py/3, width=w/3, height=h/3,
                                       reason='대조되지 않은 사진 기호'))
                continue
            error, item, size = match
            if item['code'] in RESTS and (error>.32 or not gap*3.2<size<gap*5):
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
            if error > .24:
                unresolved.append(dict(x=px/3, y=py/3, reason='사진 기호 모양을 확인해 주세요',
                                       proposed=hex(item['code']), error=error))
    # Repeat dots require both members of the conventional pair *at* a bar
    # boundary. Specks from a removed stem cannot invent playback repeats.
    filtered = []
    for symbol in symbols:
        if symbol['code'] in (0xE040, 0xE041):
            continue
        if symbol['code'] == 0xE044:
            continue
        if 0xE080 <= symbol['code'] <= 0xE089:
            continue
        filtered.append(symbol)
    # Read paired repeat dots directly at their two conventional staff spaces.
    for staff in systems:
        g = staff['space']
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
    _tempo(binary, systems[0], filtered, chars)
    for staff in systems if printed_layout else systems[:1]:
        count = len(filtered)
        _time_signature(binary, staff, filtered,.75 if printed_layout else .76,1.8 if printed_layout else .8)
        if len(filtered) == count:
            # Local page curvature can move the paired digits relative to the
            # staff average. Require agreement at two adjacent raster phases.
            for sign in (1,-1):
                pairs = []
                for delta in (1,2):
                    trial = []
                    shifted = dict(staff, top=staff['top']+sign*delta)
                    _time_signature(binary, shifted, trial, .76, 1.8 if printed_layout else .8)
                    pairs.append(trial)
                if pairs[0] and [g['code'] for g in pairs[0]] == [g['code'] for g in pairs[1]]:
                    filtered.extend(pairs[0])
                    break
    return filtered, chars, lines, curves, unresolved


def _time_signature(binary, staff, symbols, minimum_mean=.76, preceding_limit=.8):
    """Require two complete vertically aligned digits; stem fragments cannot vote."""
    gap = staff['space']
    font = ImageFont.truetype(str(FONTS/'Bravura.otf'), round(gap*4))
    height, width = round(gap*4)+1, round(gap*1.9)
    top = round(staff['top'])
    if top+height > binary.shape[0]:
        return
    valid_rows = np.ones((height, width), bool)
    for line in range(5):
        y = round(line*gap)
        valid_rows[max(0,y-2):y+3] = False
    patterns = {}
    for digit in range(1, 10):
        image = Image.new('L', (width, height))
        draw = ImageDraw.Draw(image)
        draw.text((0, gap), chr(0xE080+digit), font=font, anchor='ls', fill=255)
        upper = (np.asarray(image) > 100) & valid_rows
        image = Image.new('L', (width, height))
        ImageDraw.Draw(image).text((0, gap*3), chr(0xE080+digit), font=font, anchor='ls', fill=255)
        lower = (np.asarray(image) > 100) & valid_rows
        patterns[digit] = upper, lower
    candidates = []
    for x in range(round(staff['x0']+gap*1.2), round(staff['x0']+gap*7)):
        patch = binary[top:top+height, x:x+width] > 0
        if patch.shape != valid_rows.shape:
            continue
        patch &= valid_rows
        preceding = binary[top:top+height, max(0,x-4):x] > 0
        preceding &= valid_rows[:, :preceding.shape[1]]
        if np.count_nonzero(preceding) > gap*preceding_limit:
            continue
        up_region, down_region = np.indices(patch.shape)[0] < gap*2, np.indices(patch.shape)[0] >= gap*2
        ranked = []
        for region, index in [(up_region, 0), (down_region, 1)]:
            observed = patch & region
            choices = []
            for digit, pattern in patterns.items():
                expected = pattern[index] & region
                denom = np.count_nonzero(expected)+np.count_nonzero(observed)
                similarity = 2*np.count_nonzero(expected & observed)/denom if denom else 0
                choices.append((similarity, digit))
            ranked.append(max(choices))
        if min(r[0] for r in ranked) >= .70 and sum(r[0] for r in ranked)/2 >= minimum_mean:
            candidates.append((sum(r[0] for r in ranked), x, ranked[0][1], ranked[1][1]))
    if not candidates:
        return
    _, x, upper, lower = max(candidates)
    if lower not in (1, 2, 4, 8):
        return
    for digit, y in [(upper, staff['top']+gap), (lower, staff['top']+gap*3)]:
        symbols.append(dict(code=0xE080+digit, x=x/3, y=y/3, width=gap/3, size=gap*4/3))


def _tempo(binary, staff, symbols, chars):
    """Two short '=' strokes plus adjacent Tinos digits, above the first staff."""
    symbols[:] = [s for s in symbols if s['code'] != 0xECA5]
    g = staff['space']
    top = max(0, int(staff['top']-g*12))
    bottom = max(top, int(staff['top']-g*1.7))
    left, right = int(staff['x0']), min(binary.shape[1], int(staff['x0']+g*28))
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
            match = _classify(mask, g, set(map(ord, '0123456789')))
            if match and match[0] < .40:
                digits.append((a, b, c, d, chr(match[1]['code'])))
        digits.sort()
        if not 2 <= len(digits) <= 3 or digits[0][0]-x-w > g:
            continue
        if any(b[0]-a[0]-a[2] > g*.7 for a, b in zip(digits, digits[1:])):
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
        return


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
        self.binary = binary
        self.width, self.height = binary.shape[1]/3, binary.shape[0]/3
        self.symbols, self.chars, self.lines, self.curves, self.unresolved = _extract(binary, systems, horizontal,self.printed_layout)
        if self.printed_layout:
            from .scan_printed import clean_symbols,silence,ties,matched_rests,open_controls
            self.symbols=clean_symbols(self.symbols,self.lines,systems)
            matched=matched_rests(binary,systems,self.symbols)
            self.symbols=[s for s in self.symbols if s['code'] not in RESTS or not any(abs(s['x']-r['x'])<r['size']*.25 and abs(s['y']-r['y'])<r['size']*.5 for r in matched)]+matched
            self.symbols.extend(open_controls(binary,systems,self.symbols))
            self.multi_rests,whole=silence(binary,systems)
            for rest in whole:
                staff=min(systems,key=lambda s:abs(s['top']/3-rest['y']))
                boundaries=staff['boundaries']
                interval=next(((a/3,b/3) for a,b in zip(boundaries,boundaries[1:]) if a<=rest['x']*3<b),None)
                if interval and not .25<(rest['x']-interval[0])/(interval[1]-interval[0])<.75:continue
                if interval and any(s['code'] in HEADS and interval[0]<s['x']<interval[1] and staff['top']-staff['space']*3<s['y']*3<staff['bottom']+staff['space']*2 for s in self.symbols):continue
                if not any(s['code']==rest['code'] and abs(s['x']-rest['x'])<2 for s in self.symbols):self.symbols.append(rest)
            self.curves.extend(ties(binary,systems,self.symbols))
        for symbol in self.symbols:
            if symbol['code'] in HEADS:symbol['printer']=True
        extracted = time.perf_counter()
        for symbol in self.symbols:
            # A geometric detection without a template score stays provisional.
            symbol["scan_confidence"] = max(0., 1.-symbol.get("scan_error", .5))
        self.labels=_labels(binary,systems,self.printed_layout)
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
        if self.printed_layout:
            from .scan_printed import beam_count
            return beam_count(self.binary,stem,space,heads)
        gap=space*3;x=round(stem['x0']*3);height,width=self.binary.shape
        counts=[]
        head_y=float(np.mean([h['y'] for h in heads]))*3
        end=max((stem['top']*3,stem['bottom']*3),key=lambda y:abs(y-head_y))
        for end in (end,):
            up=end<head_y
            top=max(0,round(end-gap*.35 if up else end-gap*2.5))
            bottom=min(height,round(end+gap*2.5 if up else end+gap*.35))
            levels=np.zeros(bottom-top,bool)
            for sign in (-1,1):
                a,b=sorted((round(x+sign*gap*.5),round(x+sign*gap*2)))
                a,b=max(0,a),min(width,b)
                if b-a<gap:continue
                roi=self.binary[top:bottom,a:b]
                levels|=np.mean(roi>0,axis=1)>.70
            runs=[]
            for y in np.flatnonzero(levels):
                if runs and y-runs[-1][-1]<=1:runs[-1].append(y)
                else:runs.append([y])
            good=[r for r in runs if gap*.24<=len(r)<=gap*.9]
            counts.append(min(3,len(good)))
        return max(counts,default=0)

    def label_text(self,staff):
        return ' '.join(('H.H '+c['word']) if c['word'].startswith(('Open','Clos')) else c['word']
                        for c in self.labels if staff['x0']<=c['x']/3<staff['x1']
                        and staff['top']-staff['space']*10<c['y']/3<staff['top'])

    def multi_rest_count(self,staff):
        for rest in getattr(self,'multi_rests',[]):
            if abs(rest['top']-staff['top'])<staff['space']*.3 and staff['x0']<rest['x0']<rest['x1']<staff['x1']:
                return rest['count']
        return None

    def finish_bar(self, bar):
        # Keep conservative review separate from duration validity; no scan is
        # silently accepted merely because its reconstructed durations add up.
        bar['review'].append(dict(reason='스캔한 악보는 틀릴 수 있으니 확인해 주세요', source='scan'))
        bar['scan_geometry']=True
        rect = bar['source_rect']
        weak = [s for s in bar['symbols'] if s.get('scan_confidence', 1.) < .76]
        if weak:
            bar['review'].append(dict(reason='사진에서 흐린 기호를 확인해 주세요', source='scan',
                                      symbols=[dict(code=s['code'], x=s['x'], y=s['y'],
                                                    confidence=s['scan_confidence']) for s in weak]))
        for item in self.unresolved:
            if rect[0] <= item['x'] < rect[2] and rect[1] <= item['y'] <= rect[3]:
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
