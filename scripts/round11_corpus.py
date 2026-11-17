"""Baseline and outline derivatives for all eighteen declared evaluation levels."""
import argparse
import hashlib
import json
import time
from scripts.round11_probe import BASE, OUT, SOURCE, PATTERNS, write
from scripts.round11_convert import convert
from backend.app.scores.importer import read_pdf

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--baseline',action='store_true');a=p.parse_args()
    rows=[]
    for song,pattern in PATTERNS.items():
        for level in (1,2,3):
            source=next(BASE.glob(pattern.format(level=level)))
            target=OUT/'corpus'/song/f'lv{level}.pdf';dest=target.parent
            start=time.monotonic()
            if a.baseline:
                score=read_pdf(source);write(dest/f'lv{level}.text.json',score)
                convert(source,target)
                row=dict(song=song,level=level,source=str(source),outline=str(target),hash=digest(score),seconds=time.monotonic()-start)
            else:raise ValueError('Choose --baseline')
            rows.append(row);print(song,level,row['hash'][:12],round(row['seconds'],2),flush=True)
            write(OUT/'baseline.json',rows)

if __name__=='__main__':main()
