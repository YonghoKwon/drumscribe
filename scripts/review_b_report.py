"""Aggregate REVIEW-B without altering gate code, matching or production configuration."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime
from backend.app.notation.instruments import BASIC, G7, group
from evaluation.metrics.onsets import counts, scores, total, TOLERANCE
from evaluation.metrics.diagnostics import confusion

PROTOCOL = json.loads((ROOT/'docs/verification/review-b-protocol.json').read_text())
SUPPLEMENT = json.loads((ROOT/'docs/verification/review-b-normalization-protocol.json').read_text())
PROTOCOL['candidates'].append(SUPPLEMENT['candidate'])
PROTOCOL['normalization_supplement'] = SUPPLEMENT
OUT = runtime.VAR/'review-b'
FIVE = {instrument: family for family, names in PROTOCOL['five_classes'].items() for instrument in names}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def half(track):
    return 'holdout' if int(hashlib.sha256(track['performance'].encode()).hexdigest(), 16) % 2 else 'selection'


def measure(reference, events, grouping, labels):
    return {label: counts([e['onset'] for e in reference if grouping(e) == label],
                          [e['onset'] for e in events if grouping(e) == label]) for label in labels}


def summarize(items):
    result = {}
    for key in ('basic', 'five', 'detail'):
        result[key] = {label: scores(total(item[key][label] for item in items)) for label in items[0][key]}
    result['micro3'] = scores(total(c for item in items for c in item['basic'].values()))
    result['micro5'] = scores(total(c for item in items for c in item['five'].values()))
    result['mean3'] = sum(scores(total(item['basic'].values()))['f1'] for item in items)/len(items)
    result['tracks'] = len(items)
    result['seconds'] = sum(item['elapsed_seconds'] for item in items)
    return result


def hybrid(baseline, adtof):
    events = [e for e in baseline if e['instrument'] not in BASIC]
    for event in adtof:
        family = BASIC.get(event['instrument'])
        if family not in ('kick', 'snare', 'hat'):
            continue
        candidates = [e for e in baseline if BASIC.get(e['instrument']) == family and abs(e['onset']-event['onset']) <= TOLERANCE]
        nearest = min(candidates, key=lambda e: abs(e['onset']-event['onset'])) if candidates else None
        events.append({**event, 'instrument': nearest['instrument'] if nearest else {'kick':'kick','snare':'snare','hat':'closed_hat'}[family]})
    return events


def matched_indices(reference, estimated, grouping):
    used = set()
    for label in set(map(grouping, reference)):
        rr = sorted((i for i in range(len(reference)) if grouping(reference[i]) == label), key=lambda i:reference[i]['onset'])
        ee = sorted((i for i in range(len(estimated)) if grouping(estimated[i]) == label), key=lambda i:estimated[i]['onset'])
        i = j = 0
        while i < len(rr) and j < len(ee):
            delta = estimated[ee[j]]['onset']-reference[rr[i]]['onset']
            if abs(delta) <= TOLERANCE+1e-12:
                used.add(rr[i]); i += 1; j += 1
            elif delta < -TOLERANCE:
                j += 1
            else:
                i += 1
    return used


def main():
    candidates = ['baseline'] + [c['id'] for c in PROTOCOL['candidates']] + ['adtof', 'hybrid']
    report = {'protocol': PROTOCOL, 'candidates': {}, 'integration': {}, 'diagnostics': {}}
    for candidate in candidates:
        all_items = []
        report['candidates'][candidate] = {}
        for name in PROTOCOL['sets']:
            manifest = load(ROOT/f'evaluation/datasets/{name}.json')
            items, exact, diffs, chunk_stats, prepared_diffs, integration_tracks = [], 0, [], [], [], []
            sampling = []
            matrices = defaultdict(Counter)
            bins = defaultdict(lambda: Counter({'reference':0, 'tp':0}))
            for track in manifest['tracks']:
                baseline = load(runtime.VAR/'evaluation'/manifest['cache_set']/(track['id']+'.json'))
                if candidate == 'baseline':
                    prediction = baseline
                elif candidate == 'hybrid':
                    other = load(OUT/'adtof'/name/(track['id']+'.json'))
                    prediction = {'events': hybrid(baseline['events'], other['events']), 'elapsed_seconds': baseline['elapsed_seconds']+other['elapsed_seconds']}
                else:
                    prediction = load(OUT/candidate/name/(track['id']+'.json'))
                reference = load(ROOT/track['reference'])
                events = prediction['events']
                sampling.extend(prediction.get('diagnostics', {}).get('chunks', []))
                item = {'id': track['id'], 'half': half(track), 'set': name,
                        'audio_sha256':track['audio_sha256'],
                        'reference_sha256':hashlib.sha256((ROOT/track['reference']).read_bytes()).hexdigest(),
                        'raw_event_fingerprint':hashlib.sha256(json.dumps(events,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                        'raw_event_count':len(events),
                        'elapsed_seconds': prediction['elapsed_seconds'],
                        'basic': measure(reference, events, lambda e: group(e['instrument']), ('kick','snare','hat')),
                        'five': measure(reference, events, lambda e: FIVE.get(e['instrument']), tuple(PROTOCOL['five_classes'])),
                        'detail': measure(reference, events, lambda e: group(e['instrument'],True), G7) if candidate != 'adtof' else {}}
                items.append(item)
                if candidate == 'public08':
                    comparable = lambda es: sorted((e['onset'],e['model_pitch'],e['velocity']) for e in es)
                    same = comparable(events) == comparable(baseline['events'])
                    exact += same
                    if not same:
                        diffs.append({'id':track['id'], 'baseline_notes':len(baseline['events']), 'official_notes':len(events), 'baseline_basic': measure(reference,baseline['events'],lambda e:group(e['instrument']),('kick','snare','hat')), 'official_basic':item['basic']})
                    diag = prediction['diagnostics']
                    chunk_stats.extend(diag['chunks'])
                    prepared_diffs.append(diag['prepared_max_abs_difference'])
                    fingerprint = lambda es: hashlib.sha256(json.dumps(comparable(es), separators=(',', ':')).encode()).hexdigest()
                    integration_tracks.append({'id':track['id'], 'audio_sha256':track['audio_sha256'], 'model_input_sha256':prediction['input_sha256'],
                        'exact_raw_events':same,'public_events_sha256':fingerprint(events),'cached_events_sha256':fingerprint(baseline['events']),
                        'chunks':len(diag['chunks']), 'capped_chunk_indices':[i for i,c in enumerate(diag['chunks']) if c['hit_limit_without_eos']],
                        **{k:v for k,v in diag.items() if k != 'chunks'}})
                if candidate == 'baseline':
                    matrix = confusion(reference, events, detail=True)
                    for row, columns in matrix.items():
                        matrices[row].update(columns)
                    hits = matched_indices(reference, events, lambda e: group(e['instrument'], True))
                    public = load(OUT/'public08'/name/(track['id']+'.json'))
                    capped = {i for i,c in enumerate(public['diagnostics']['chunks']) if c['hit_limit_without_eos']}
                    density = Counter(int(e['onset']) for e in reference)
                    for i,e in enumerate(reference):
                        boundary = min(e['onset']%2.56, 2.56-e['onset']%2.56) <= .05
                        labels = ['boundary_50ms' if boundary else 'interior', 'density_lt5' if density[int(e['onset'])]<5 else 'density_ge5', f'velocity_{e["velocity"]//32}', 'capped_chunk' if int(e['onset']/2.56) in capped else 'eos_chunk']
                        if group(e['instrument'],True) == 'ride':
                            labels += [f'ride_pitch_{e["egmd_pitch"]}', f'ride_kit_{track["kit"]}', 'ride_capped' if int(e['onset']/2.56) in capped else 'ride_eos']
                        for label in labels:
                            bins[label]['reference'] += 1
                            bins[label]['tp'] += i in hits
            all_items.extend(items)
            result = {'all': summarize(items), 'tracks': items}
            thresholds = (.85,.75,.80) if name == 'drums_only' else (.75,.65,.70)
            actual = result['all']
            if sampling:
                result['sampling'] = {'chunks':len(sampling), 'capped_without_eos':sum(c['hit_limit_without_eos'] for c in sampling),
                    'max_tokens':max(c['length'] for c in sampling),
                    'capped_decoded_notes':sum(c['notes'] for c in sampling if c['hit_limit_without_eos']),
                    'capped_unique_decoded_notes':sum(c.get('unique_decoded_notes',0) for c in sampling if c['hit_limit_without_eos']) if all('unique_decoded_notes' in c for c in sampling) else None,
                    'capped_last_onset_mean':sum(c['last_onset'] or 0 for c in sampling if c['hit_limit_without_eos'])/max(1,sum(c['hit_limit_without_eos'] for c in sampling)),
                    'capped_examples':[c for c in sampling if c['hit_limit_without_eos']][:5]}
            actual['gate3'] = 'PASS' if (actual['micro3']['f1'] >= thresholds[0] and all(v['f1'] >= thresholds[1] for v in actual['basic'].values()) and actual['mean3'] >= thresholds[2]) else 'FAIL'
            actual['G7'] = ('PASS' if all(v['reference'] >= 30 and v['f1'] >= .60 for v in actual['detail'].values()) else 'FAIL') if candidate != 'adtof' else 'UNSUPPORTED_FAIL'
            if candidate == 'baseline':
                previous = load(ROOT/f'evaluation/results/{name}.json')
                assert actual['micro3'] == previous['micro']
                assert actual['basic'] == previous['per_class']
                assert actual['detail'] == previous['detail']
            for split in ('selection','holdout'):
                subset = [item for item in items if item['half'] == split]
                result[split] = summarize(subset) if subset else None
            report['candidates'][candidate][name] = result
            if candidate == 'public08':
                report['integration'][name] = {'exact_tracks':exact,'total_tracks':len(items),'differences':diffs,
                    'chunks':len(chunk_stats), 'limit_without_eos':sum(c['hit_limit_without_eos'] for c in chunk_stats),
                    'max_observed_token_length':max(c['length'] for c in chunk_stats),
                    'max_prepared_waveform_difference':max(prepared_diffs), 'tracks':integration_tracks}
            if candidate == 'baseline':
                report['diagnostics'][name] = {'confusion_detail':{r:dict(c) for r,c in matrices.items()},
                    'recall_bins':{k:{**v,'recall':v['tp']/v['reference'] if v['reference'] else 0} for k,v in bins.items()}}
        report['candidates'][candidate]['pooled'] = {split:summarize([i for i in all_items if i['half'] == split]) for split in ('selection','holdout')}
    chosen = max(PROTOCOL['candidates'], key=lambda c: report['candidates'][c['id']]['pooled']['selection']['micro3']['f1'])['id']
    report['selected_on_even_performances'] = chosen
    destination = ROOT/'evaluation/results/review-b.json'
    destination.write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    rows = ['| 구성 | 드럼 3종 F1 | 밴드 3종 F1 | 드럼 5종 F1 | 밴드 5종 F1 | 선택 / 검증 3종 F1 |', '|---|---:|---:|---:|---:|---:|']
    for candidate in candidates:
        value = report['candidates'][candidate]
        rows.append(f'| {candidate} | {value["drums_only"]["all"]["micro3"]["f1"]:.6f} | {value["band_mix"]["all"]["micro3"]["f1"]:.6f} | {value["drums_only"]["all"]["micro5"]["f1"]:.6f} | {value["band_mix"]["all"]["micro5"]["f1"]:.6f} | {value["pooled"]["selection"]["micro3"]["f1"]:.6f} / {value["pooled"]["holdout"]["micro3"]["f1"]:.6f} |')
    table = '\n'.join(rows)+'\n'
    (ROOT/'evaluation/results/review-b.md').write_text(table, encoding='utf-8')
    print(table)
    print('Selection winner:', chosen)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
