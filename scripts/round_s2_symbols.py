"""Compare vector landmarks and raster detections in source PDF points."""
from collections import defaultdict
import re

import cv2
import numpy as np
from scipy.spatial import cKDTree

from backend.app.scores.importer import _glyphs, _staffs, HEADS, FLAGS, RESTS


def glyph_kind(code):
    if code in HEADS:
        return f'head-{code:04x}'
    if code in FLAGS:
        return 'flag'
    if code in RESTS:
        return 'rest'
    if code in (0xe044, 0xe1e7):
        return 'dot'
    if 0xe080 <= code <= 0xe089:
        return 'meter'
    if code == 0xeca5:
        return 'tempo'


def features(page, scan=False):
    points = []
    staffs = _staffs(page)
    if not staffs:
        raise ValueError('No referenceable staff geometry')
    gap = np.median([s['space'] for s in staffs])
    systems = defaultdict(list)
    for s in staffs:
        systems[s['top']].append(s)
    for y, bars in systems.items():
        left, right = min(s['x0'] for s in bars), max(s['x1'] for s in bars)
        for i in range(5):
            points.append(('staff', '', (left+right)/2, y+i*bars[0]['space']))
        # Staff segmentation is what the interpreter actually uses. MS4 can
        # additionally encode an interior barline in a continuous staff.
        limits = {x for s in bars for x in (s['x0'], s['x1'])}
        for line in page.lines:
            if line['width'] < .3 and abs(line['top']-y) < .22*gap and abs(line['bottom']-y-4*gap) < .22*gap:
                if not any(abs(x-line['x0']) < .5*gap for x in limits):
                    limits.add(line['x0'])
        points.extend(('bar', '', x, y+2*gap) for x in limits)
    for g in page.symbols if scan else _glyphs(page):
        kind = glyph_kind(g['code'])
        if kind:
            points.append((kind, str(g['code']), g['x'], g['y']))
    for line in page.lines:
        if line['width'] >= .3 or not 1.6*gap < line['height'] < 12*gap:
            continue
        if any(abs(line['top']-y) < .25*gap and abs(line['bottom']-y-4*gap) < .25*gap for y in systems):
            continue
        points.append(('stem', '', line['x0'], (line['top']+line['bottom'])/2))
    for p in [*page.rects, *page.curves]:
        curved = any(seg[0]=='c' for seg in p.get('path', []))
        if curved and p['width'] > gap*.8 and p['height'] < 2*gap and any(
                s['x0']-gap < p['x0'] < s['x1'] and s['top']-3*gap < p['top'] < s['bottom']+2*gap
                for s in staffs):
            kind = 'tie'
        elif p['fill'] and not curved and p['width'] > .8*gap and .15*gap < p['height'] < 3*gap:
            kind = 'beam'
        else:
            continue
        points.append((kind, '', (p['x0']+p['x1'])/2, (p['top']+p['bottom'])/2))
    for c in page.chars:
        if c['text'] in tuple('0123456789='):
            points.append(('digit', c['text'], c['x0'], page.height-c['matrix'][5]))
    if scan:
        points.extend(('word', c['word'].lower(), c['x']/3, (c['y']+c['height'])/3) for c in page.labels)
    else:
        for w in page.extract_words(return_chars=True):
            for m in re.finditer(r'open|closed?|ride|d\.s\.|fine|coda|segno|d\.c\.', w['text'], re.I):
                c = w['chars'][m.start()]
                points.append(('word', m[0].lower(), c['x0'], page.height-c['matrix'][5]))
    return points, float(gap)


def compare(original, detected, geometry, dpi):
    truth, gap = features(original)
    found, _ = features(detected, True)
    # Undo scan local flattening, paper rectification and synthetic camera warp.
    xy = np.array([p[2:] for p in found], np.float64)*3
    displacement = detected.displacement
    if displacement is not None:
        ix, iy = np.rint(xy).astype(int).T
        xy[:, 1] += displacement[iy.clip(0, displacement.shape[0]-1), ix.clip(0, displacement.shape[1]-1)]
    xy = cv2.perspectiveTransform(xy[None], detected.inverse)[0]/detected.render_scale
    xy *= dpi/72
    xy = cv2.perspectiveTransform(xy[None], np.linalg.inv(geometry['matrix']))[0]*72/dpi
    groups = defaultdict(lambda: [[], []])
    for kind, label, x, y in truth:
        groups[kind, label][0].append((x, y))
    for (kind, label, *_), point in zip(found, xy):
        groups[kind, label][1].append(point)
    counts = defaultdict(lambda: [0, 0, 0])
    for (kind, label), (want, got) in groups.items():
        # Count at most once on each side, prioritizing nearest compatible pair.
        pairs = []
        tolerance = (.8 if kind in ('stem','beam','tie','word','tempo','bar','staff') else .45)*gap
        if got and want:
            tree = cKDTree(got)
            for i, neighbors in enumerate(tree.query_ball_point(want, tolerance)):
                pairs.extend((np.linalg.norm(np.subtract(want[i], got[j])), i, j) for j in neighbors)
        used, seen = set(), set()
        for _, i, j in sorted(pairs):
            if i not in used and j not in seen:
                used.add(i)
                seen.add(j)
        row = counts[kind]
        row[0] += len(used)
        row[1] += len(want)
        row[2] += len(got)
    return dict(counts)
