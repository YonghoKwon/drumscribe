"""Maximum-cardinality chronological 1:1 matching in the fixed +/-50 ms window."""
TOLERANCE = 0.050


def counts(reference, estimated):
    reference, estimated = sorted(reference), sorted(estimated)
    i = j = tp = 0
    while i < len(reference) and j < len(estimated):
        delta = estimated[j] - reference[i]
        if abs(delta) <= TOLERANCE + 1e-12:
            tp += 1
            i += 1
            j += 1
        elif delta < -TOLERANCE:
            j += 1
        else:
            i += 1
    return {'tp': tp, 'fp': len(estimated)-tp, 'fn': len(reference)-tp,
            'reference': len(reference), 'estimated': len(estimated)}


def scores(c):
    denominator = 2*c['tp'] + c['fp'] + c['fn']
    return {**c, 'precision': c['tp']/(c['tp']+c['fp']) if c['tp']+c['fp'] else 0.0,
            'recall': c['tp']/(c['tp']+c['fn']) if c['tp']+c['fn'] else 0.0,
            'f1': 2*c['tp']/denominator if denominator else 0.0}


def total(items):
    items = tuple(items)
    return {key: sum(item[key] for item in items) for key in ('tp','fp','fn','reference','estimated')}
