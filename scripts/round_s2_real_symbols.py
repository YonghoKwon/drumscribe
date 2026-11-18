"""Score hand-marked landmarks in frozen, independently prepared scan crops.

Coordinates refer only to the named evidence PNG scaled to at most 1000px.
Each rectangle was exhaustively marked for the named class, not for other ink.
"""
import sys
import cv2
import numpy as np
from PIL import Image
import pdfplumber

from scripts.round_s2_measure import OUT, prior, scan, write, load
from scripts.round_s2_symbols import features

def registration(page, crop):
    small = lambda im: cv2.resize(im, None, fx=.32, fy=.32, interpolation=cv2.INTER_AREA)
    _, _, _, loc = cv2.minMaxLoc(cv2.matchTemplate(small(page), small(crop), cv2.TM_CCOEFF_NORMED))
    x,y = (round(v/.32) for v in loc)
    left,top = max(0,x-8),max(0,y-8)
    roi = page[top:y+crop.shape[0]+9,left:x+crop.shape[1]+9]
    _,q,_,loc = cv2.minMaxLoc(cv2.matchTemplate(roi,crop,cv2.TM_CCOEFF_NORMED))
    if q<.92:
        raise ValueError(f'Crop registration {q:.3f}')
    return np.array([left+loc[0],top+loc[1]])


def main(tag):
    root=prior.ROOT/'scan-geudae'
    ref=load(root/'reference.json')
    source=ref['source']['source_path']
    with pdfplumber.open(source) as doc:
        pages = [scan.ScanPage(doc.pages[0],source)]
        pages.append(scan.ScanPage(doc.pages[1],source,printed_layout=pages[0].printed_layout))
    rows=[]
    for name,region in load(OUT/'real-landmarks.json').items():
        regions=region['regions']
        i=region['page']-1
        info=ref['source']['pages'][i]
        original=np.asarray(Image.open(root/f'page-{i+1}.png').convert('L'))
        crop=np.asarray(Image.open(root/(name+'.png')).convert('L'))
        offset=registration(original,crop)
        scale=min(1,1000/crop.shape[1])
        page=pages[i]
        landmarks,gap=features(page,True)
        xy=np.array([p[2:] for p in landmarks])*3
        if page.displacement is not None:
            x,y=xy.round().astype(int).T
            h,w=page.displacement.shape
            xy[:,1]+=page.displacement[y.clip(0,h-1),x.clip(0,w-1)]
        xy=cv2.perspectiveTransform(xy[None],page.inverse)[0]/page.render_scale
        ratio=np.divide(info['render_size'],info['size_pt'])
        xy=(xy*ratio-offset)*scale
        # Convert one rectified staff space to rendered crop pixels.
        mapped_gap=gap*3/page.render_scale*ratio[1]*scale
        for kind,(left,top,right,bottom),truth in regions:
            got=[(x,y) for (k,*_), (x,y) in zip(landmarks,xy)
                 if k==kind and left<=x<=right and top<=y<=bottom]
            pairs=sorted((np.linalg.norm(np.subtract(p,q)),i,j) for i,p in enumerate(truth) for j,q in enumerate(got))
            claimed=set(); matched=set()
            for dist,i0,j in pairs:
                if dist<=mapped_gap*.8 and i0 not in claimed and j not in matched:
                    claimed.add(i0)
                    matched.add(j)
            rows.append(dict(image=name,kind=kind,tp=len(claimed),truth=len(truth),found=len(got),
                             want_xy=truth,found_xy=got,space=mapped_gap))
    write(OUT/(tag+'-real-symbols.json'),rows)


if __name__=='__main__':
    main(sys.argv[1])
