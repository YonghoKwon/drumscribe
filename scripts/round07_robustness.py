"""All remaining PDFs, excluding all 12 named evaluation PDFs, never ZIPs."""
from pathlib import Path
from collections import Counter
import sys,time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.round07_pdf_eval import BASE,OUT,PATTERNS,read_pdf,write


def main():
    excluded={p for pattern in PATTERNS.values() for level in (1,2,3) for p in BASE.glob(pattern.format(level=level))}
    rows=[]
    for path in sorted(BASE.glob('*.pdf')):
        if path in excluded:continue
        started=time.perf_counter()
        try:
            score=read_pdf(path)
            dest=OUT/'robustness'/path.stem
            write(dest/'import.json',score)
            total=len(score['bars']);valid=sum(b['duration_valid'] for b in score['bars'])
            row=dict(pdf=path.name,measures=total,duration_valid=valid,ratio=valid/total,
                     invalid_reviewed=all(b['review'] for b in score['bars'] if not b['duration_valid']),
                     review_bars=sum(bool(b['review']) for b in score['bars']),seconds=time.perf_counter()-started,
                     P3=valid/total>=.99,glyph_inventory=score['glyph_inventory'])
        except Exception as exc:row=dict(pdf=path.name,error=str(exc),P3=False,seconds=time.perf_counter()-started)
        rows.append(row);print(path.name,row.get('ratio'),row.get('error',''),flush=True)
    write(OUT/'robustness.json',rows)
    print('P3',sum(r['P3'] for r in rows),'/',len(rows))


if __name__=='__main__':main()
