"""Selection-only cymbal residuals; exact score never changes."""
from collections import Counter
from evaluation.real import grids,errors
from scripts.round05_workflow import OUT,REPORT,TUNING,read,write


def attribution(rr,pp):
    missing,extra=rr-pp,pp-rr;confusion=Counter();shifts=Counter()
    for r in sorted(missing):
        candidates=sorted(p for p in extra if p[:2]==r[:2])
        if candidates:
            p=candidates[0];missing.remove(r);extra.remove(p);confusion[r[2]+'->'+p[2]]+=1
    for r in sorted(missing):
        candidates=sorted(p for p in extra if p[2]==r[2] and abs((p[0]-r[0])*16+p[1]-r[1])==1)
        if candidates:
            p=candidates[0];missing.remove(r);extra.remove(p);shifts[r[2]]+=1
    return dict(missed=dict(Counter(x[2] for x in missing)),false_positive=dict(Counter(x[2] for x in extra)),
                confusion=dict(confusion),one_tick_shift=dict(shifts),exact_by_class=dict(Counter(x[2] for x in rr&pp)),
                policy='exact TP reserved, residual cross-class same-cell lexical pairing, then same-class +/-one-cell; diagnostic only')


def main():
    rows=read(REPORT/'round-05-diagnosis.json')
    for row in rows:
        ref=read(OUT/row['song']/f'lv{row["level"]}.reference.json')
        mode=row['policy'].split('-')[0]
        bank=read(OUT/row['song']/f'lv{row["level"]}/round05/{row["input"]}-{mode}.json')
        rr,pp=grids(ref,bank['variants'][row['policy']],bank['duration'])
        row['metrics']['residual_by_class']=attribution(rr,pp)
    write(REPORT/'round-05-diagnosis.json',rows)
    print('Selection-only residuals',len(rows),flush=True)


if __name__=='__main__':main()
