"""Diagnostic confusion only; never used for matching scores or gate decisions."""
from collections import Counter, defaultdict
from backend.app.notation.instruments import group
from evaluation.metrics.onsets import TOLERANCE


def confusion(reference, estimated, detail=False):
    def label(event):
        return group(event['instrument'], detail) or 'other'

    refs = sorted(reference, key=lambda x: (x['onset'], label(x)))
    ests = sorted(estimated, key=lambda x: (x['onset'], label(x)))
    used_ref, used_est, matrix = set(), set(), defaultdict(Counter)
    # Reserve the same-class chronological matches first, as in the scored metric.
    for name in sorted({label(x) for x in refs + ests}):
        rr = [i for i, x in enumerate(refs) if label(x) == name]
        ee = [i for i, x in enumerate(ests) if label(x) == name]
        i = j = 0
        while i < len(rr) and j < len(ee):
            r, e = rr[i], ee[j]
            delta = ests[e]['onset'] - refs[r]['onset']
            if abs(delta) <= TOLERANCE + 1e-12:
                matrix[name][name] += 1
                used_ref.add(r)
                used_est.add(e)
                i += 1
                j += 1
            elif delta < -TOLERANCE:
                j += 1
            else:
                i += 1
    # Pair residual cross-class hits chronologically inside the SAME 50ms window.
    rr = [i for i in range(len(refs)) if i not in used_ref]
    ee = [i for i in range(len(ests)) if i not in used_est]
    i = j = 0
    while i < len(rr) and j < len(ee):
        r, e = rr[i], ee[j]
        delta = ests[e]['onset'] - refs[r]['onset']
        if abs(delta) <= TOLERANCE + 1e-12:
            matrix[label(refs[r])][label(ests[e])] += 1
            used_ref.add(r)
            used_est.add(e)
            i += 1
            j += 1
        elif delta < -TOLERANCE:
            j += 1
        else:
            i += 1
    for i, event in enumerate(refs):
        if i not in used_ref:
            matrix[label(event)]['no_prediction'] += 1
    for i, event in enumerate(ests):
        if i not in used_est:
            matrix['no_reference'][label(event)] += 1
    return {row: dict(cols) for row, cols in sorted(matrix.items())}
