"""Recall by reference velocity, assigning full-set matches before binning."""
from backend.app.notation.instruments import group
from evaluation.metrics.onsets import TOLERANCE, counts

BANDS = ((0, 31), (32, 63), (64, 95), (96, 127))


def recall_bands(reference, estimated):
    # Same chronological one-to-one matching as scored counts. Never rematch
    # bins independently: one prediction cannot detect two reference hits.
    hits = set()
    grouping = lambda e: group(e['instrument'], True)
    for label in set(map(grouping, reference)):
        refs = sorted((i for i, e in enumerate(reference) if grouping(e) == label), key=lambda i: reference[i]['onset'])
        ests = sorted(e['onset'] for e in estimated if grouping(e) == label)
        i = j = 0
        matched = 0
        while i < len(refs) and j < len(ests):
            delta = ests[j] - reference[refs[i]]['onset']
            if abs(delta) <= TOLERANCE + 1e-12:
                hits.add(refs[i]); matched += 1; i += 1; j += 1
            elif delta < -TOLERANCE:
                j += 1
            else:
                i += 1
        assert matched == counts([reference[k]['onset'] for k in refs], ests)['tp']
    return {f'{low}~{high}': {'reference': sum(low <= e['velocity'] <= high for e in reference),
                             'tp': sum(i in hits and low <= e['velocity'] <= high for i, e in enumerate(reference))}
            for low, high in BANDS}
