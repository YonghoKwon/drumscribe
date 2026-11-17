"""Tuning PDF metrics. Does not read or write ROUND-07 difference files."""
import argparse
from collections import Counter
from copy import deepcopy
import time
from scripts.round08_common import *
from scripts.round07_probe import BASE
from scripts.round07_pdf_eval import PATTERNS
from backend.app.scores.importer import read_pdf, answer_mapping
from evaluation.real import grids, set_score

PATTERNS={**PATTERNS,'hama':'*하마_Lv{level}.pdf','oort':'*오르트_구름_Lv{level}.pdf'}

def metric(score,ref):
    raw=[dict(instrument=h['instrument'],onset=ref['first_downbeat_seconds']+((b['number']-1)*16+h['tick'])*15/ref['bpm'])
         for b in score['bars'] for h in b['hits']]
    rr,pp=grids(ref,raw,ref['first_downbeat_seconds']+len(score['bars'])*240/ref['bpm'])
    return dict(P1=score['bpm']==ref['bpm'] and score['time_signature']==ref['time_signature'] and len(score['bars'])==ref['unfolded_total_measures'],
                P2=set_score(rr,pp),instruments={i:set_score({x for x in rr if x[2]==i},{x for x in pp if x[2]==i}) for i in sorted({x[2] for x in rr|pp})})

def evaluate(song,level,score=None):
    confirmation_guard(song=song)
    dest=OUT/'pdf'/song/f'lv{level}'
    start=time.perf_counter()
    if score is None:score=read_pdf(next(BASE.glob(PATTERNS[song].format(level=level))))
    write(dest/'import.json',score)
    row=dict(song=song,level=level,bpm=score['bpm'],measures=len(score['bars']),seconds=time.perf_counter()-start,
             duration_valid=sum(b['duration_valid'] for b in score['bars']),questions=score.get('questions',[]),references={})
    answered=deepcopy(score)
    for q in answered.get('questions',[]):answer_mapping(answered,q['id'],'ride')
    # This is a declared manual alternative, never used to choose the gate.
    for version,suffix in [('v1',''),('v2','.v2')]:
        path=SOURCE/song/f'lv{level}.reference{suffix}.json'
        if not path.exists():continue
        before=digest(path);ref=read(path)
        row['references'][version]=dict(sha256=before,automatic=metric(score,ref),answered_ride=metric(answered,ref))
        if (song,level) in TUNING:
            old=runtime.VAR/'qa/round07/pdf'/song/f'lv{level}/import.json'
            if old.exists():row['references'][version]['round07']=metric(read(old),ref)
        assert digest(path)==before
    row['gate_reference']='v2' if 'v2' in row['references'] else 'v1'
    selected=row['references'].get(row['gate_reference'],{}).get('automatic',{})
    row['P1']=selected.get('P1');row['P2']=selected.get('P2',{}).get('f1')
    row['P2_pass']=row['P2'] is not None and row['P2']>=.98
    write(dest/'metrics.json',row)
    print(song,level,'P1',row['P1'],'P2',row['P2'],'ref',row['gate_reference'],flush=True)
    return row

def robustness():
    excluded={p for pattern in PATTERNS.values() for level in (1,2,3) for p in BASE.glob(pattern.format(level=level))}
    # Also exclude the unused Solo variant of the held-out song.
    excluded.update(BASE.glob('*오르트*'))
    rows=[]
    for path in sorted(BASE.glob('*.pdf')):
        if path in excluded:continue
        dest=OUT/'pdf/robustness'/path.stem
        try:
            score=read_pdf(path);write(dest/'import.json',score)
            total=len(score['bars']);valid=sum(b['duration_valid'] for b in score['bars'])
            old=runtime.VAR/'qa/round07/pdf/robustness'/path.stem/'import.json'
            prior=read(old) if old.exists() else None
            causes=Counter();classified=[]
            for b in prior['bars'] if prior else []:
                if b['duration_valid']:continue
                # Explicit evidence categories, not a rule to force bar sums.
                if any(g['beams']==3 for g in b['rhythm']):cause='tremolo_or_partial_beam'
                elif any(t in b['text'] for t in ('3','5','6','7')):cause='tuplet_or_small_rhythmic_head'
                elif any(h.get('flam') for h in b['hits']):cause='grace_or_voice_grouping'
                else:cause='beam_dot_or_voice_unresolved'
                causes[cause]+=1
                classified.append(dict(measure=b['number'],cause=cause,before=b['duration_quarters'],after=score['bars'][b['number']-1]['duration_quarters'],fixed=score['bars'][b['number']-1]['duration_valid']))
            write(dest/'classification.json',classified)
            row=dict(pdf=path.name,measures=total,duration_valid=valid,ratio=valid/total,P3=valid/total>=.99,
                     before_valid=sum(b['duration_valid'] for b in prior['bars']) if prior else None,
                     causes=dict(causes),invalid_reviewed=all(b['review'] for b in score['bars'] if not b['duration_valid']))
        except Exception as exc:row=dict(pdf=path.name,P3=False,error=str(exc))
        rows.append(row);print(path.name,row.get('before_valid'),row.get('duration_valid'),row['P3'],flush=True)
    write(OUT/'pdf/robustness.json',rows)
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tuning',action='store_true');p.add_argument('--robustness',action='store_true');a=p.parse_args()
    if a.tuning:write(OUT/'pdf/tuning.json',[evaluate(*pair) for pair in TUNING])
    if a.robustness:robustness()
