"""Read the printed Korean ritardando direction from Hangul stroke geometry."""
import cv2
import numpy as np


def tempo_directions(binary, systems):
    from .scan import _components
    directions = []
    for staff in systems:
        gap = staff['space']
        x0 = max(0,round(staff['x0']-gap))
        x1 = min(binary.shape[1],round(staff['x1']+gap))
        for start, stop in ((staff['top']-8*gap,staff['top']-.5*gap),
                            (staff['bottom']+.3*gap,staff['bottom']+7*gap)):
            top = max(0,round(start))
            ink = binary[top:max(top,round(stop)),x0:x1]
            if not ink.size:
                continue
            parts = list(_components(ink))
            boxes = []
            for x,y,w,h,area,mask in parts:
                if not (.55*gap<w<1.9*gap and .30*gap<h<.95*gap and 1.45<w/h<3.1):
                    continue
                _, holes = cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
                if holes is not None and any(c[3]>=0 for c in holes[0]):
                    boxes.append((x,y,w,h))
            for x,y,w,h in boxes:
                for xx,yy,ww,hh in boxes:
                    advance=xx-x
                    if not 1.25*w<advance<2.1*w or abs(y-yy)>h*.3 or abs(w-ww)>w*.2 or abs(h-hh)>h*.3:
                        continue
                    # 점점 has identical upper strokes and two bottom ㅁ boxes.
                    a,b=max(0,round(y-advance*.57)),y-1
                    p,q=ink[a:b,x-1:x+w+1],ink[a:b,xx-1:xx+w+1]
                    if p.shape!=q.shape or p.size==0 or not np.any(p):continue
                    agreement=cv2.matchTemplate(p,q,cv2.TM_CCORR_NORMED)[0,0]
                    if agreement<.62:continue
                    # 느 has an isolated wide bottom ㅡ below ㄴ. 리 and 게
                    # each end with an independent, nearly full-height ㅣ.
                    bases=[c for c in parts if 1.95*advance<c[0]-x<2.65*advance
                           and c[2]>.62*advance and c[3]<.19*advance and abs(c[1]+c[3]-y-h)<.2*advance]
                    uprights=[c[0] for c in parts if c[2]<.19*advance and .63*advance<c[3]<1.03*advance
                              and abs(c[1]+c[3]-y-h)<.2*advance]
                    if any(any(1.45*advance<z-base[0]<1.92*advance and
                               any(.84*advance<u-z<1.18*advance for u in uprights)
                               for z in uprights) for base in bases):
                        directions.append(dict(word='점점 느리게',x=(x+x0)/3,
                                               y=(y+top)/3,staff_top=staff['top']/3))
    return directions
