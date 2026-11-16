"""Diagnostic partitions only; scored matching remains evaluation.metrics.onsets."""
from collections import Counter, defaultdict
from evaluation.metrics.onsets import TOLERANCE


def exact_confusion(reference, estimated):
    """Reserve exact labels, then pair residual events inside the same 50ms."""
    refs=sorted(reference,key=lambda e:(e['onset'],e['instrument']))
    preds=sorted(estimated,key=lambda e:(e['onset'],e['instrument']))
    used_r=set();used_p=set();matrix=defaultdict(Counter)
    for label in sorted({e['instrument'] for e in refs+preds}):
        rr=[i for i,e in enumerate(refs) if e['instrument']==label]
        pp=[i for i,e in enumerate(preds) if e['instrument']==label]
        i=j=0
        while i<len(rr) and j<len(pp):
            r,p=rr[i],pp[j]; delta=preds[p]['onset']-refs[r]['onset']
            if abs(delta)<=TOLERANCE+1e-12:
                matrix[label][label]+=1;used_r.add(r);used_p.add(p);i+=1;j+=1
            elif delta < -TOLERANCE:j+=1
            else:i+=1
    rr=[i for i in range(len(refs)) if i not in used_r]
    pp=[i for i in range(len(preds)) if i not in used_p]
    i=j=0
    while i<len(rr) and j<len(pp):
        r,p=rr[i],pp[j];delta=preds[p]['onset']-refs[r]['onset']
        if abs(delta)<=TOLERANCE+1e-12:
            matrix[refs[r]['instrument']][preds[p]['instrument']]+=1
            used_r.add(r);used_p.add(p);i+=1;j+=1
        elif delta < -TOLERANCE:j+=1
        else:i+=1
    for i,e in enumerate(refs):
        if i not in used_r:matrix[e['instrument']]['no_prediction']+=1
    for i,e in enumerate(preds):
        if i not in used_p:matrix['no_reference'][e['instrument']]+=1
    return {r:dict(c) for r,c in matrix.items()}


def grid_errors(reference, prediction, label):
    """Exact cells first; residual one-cell shifts, then cross-class same cell.

    Tuples contain (absolute tick, family). Counts partition both sides without
    changing grid F1 or reusing any prediction. Cross-class pairing is diagnostic.
    """
    correct=reference & prediction
    rr=reference-correct; pp=prediction-correct
    matched_r=set();matched_p=set();shift=wrong=0
    for r in sorted(x for x in rr if x[1]==label):
        candidates=sorted(p for p in pp-matched_p if p[1]==label and abs(p[0]-r[0])==1)
        if candidates:
            matched_r.add(r);matched_p.add(candidates[0]);shift+=1
    for r in sorted(x for x in rr-matched_r if x[1]==label):
        candidates=sorted(p for p in pp-matched_p if p[0]==r[0] and p[1]!=label)
        if candidates:
            matched_r.add(r);matched_p.add(candidates[0]);wrong+=1
    return {'reference':sum(x[1]==label for x in reference),
            'correct':sum(x[1]==label for x in correct),'one_cell_shift':shift,
            'other_instrument':wrong,'missed':sum(x[1]==label for x in rr-matched_r),
            'false_positive':sum(x[1]==label for x in pp-matched_p)}
