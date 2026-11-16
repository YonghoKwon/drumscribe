"""Aggregate the same fixed matching rules for informational reference subsets."""
from backend.app.notation.instruments import G7, group
from evaluation.metrics.onsets import counts, scores, total


def event_counts(reference, estimated):
    result = {}
    for key, labels, grouping in (
        ('per_class', ('kick', 'snare', 'hat'), lambda e: group(e['instrument'])),
        ('detail', G7, lambda e: group(e['instrument'], True)),
        ('individual_toms', ('high_tom', 'mid_tom', 'floor_tom'), lambda e: e['instrument']),
    ):
        result[key] = {label: counts([e['onset'] for e in reference if grouping(e) == label],
                                    [e['onset'] for e in estimated if grouping(e) == label]) for label in labels}
    return result


def aggregate(tracks):
    result = {key: {label: scores(total(t[key][label] for t in tracks)) for label in tracks[0][key]}
              for key in ('per_class', 'detail', 'individual_toms')}
    result['micro'] = scores(total(c for t in tracks for c in t['per_class'].values()))
    result['track_mean_f1'] = sum(scores(total(t['per_class'].values()))['f1'] for t in tracks) / len(tracks)
    result['policy'] = 'Reference velocity >=32 only; all predictions retained; informational, never gated'
    return result
