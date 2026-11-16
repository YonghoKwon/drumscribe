"""One command, fixed manifests, raw onset scores and immutable gate thresholds."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import time
from backend.app import runtime
from backend.app.notation.instruments import G7, group
from backend.app.pipeline.transcribe import transcribe
from evaluation.metrics.onsets import counts, scores, total


def evaluate(set_name, detail=False):
    manifest_path = runtime.ROOT / f'evaluation/datasets/{set_name}.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if len({x['id'] for x in manifest['tracks']}) != len(manifest['tracks']):
        raise RuntimeError('Evaluation IDs must be globally unique')
    output = runtime.VAR / 'evaluation' / set_name
    output.mkdir(parents=True, exist_ok=True)
    by_class = defaultdict(list)
    detail_classes = defaultdict(list)
    individual_toms = defaultdict(list)
    tracks = []
    for track in manifest['tracks']:
        cache = output / (track['id'] + '.json')
        if cache.exists():
            prediction = json.loads(cache.read_text(encoding='utf-8'))
            if prediction.get('audio_sha256') != track['audio_sha256']:
                raise RuntimeError('Cached predictions belong to a different audio file')
            if prediction.get('model') != 'adt-str 1.0.0' or prediction.get('variant') != 'setting-tau-0.8':
                raise RuntimeError('Cached predictions belong to a different transcription model')
        else:
            path = runtime.ROOT / track['audio']
            if hashlib.sha256(path.read_bytes()).hexdigest() != track['audio_sha256']:
                raise RuntimeError('Frozen audio hash mismatch')
            if set_name == 'band_mix':
                from backend.app.pipeline.separate import separate
                separation_start = time.perf_counter()
                path = separate(path, output / track['id'])
                separation_seconds = time.perf_counter()-separation_start
            else:
                separation_seconds = 0.0
            prediction = transcribe(path)
            prediction['separation_seconds'] = separation_seconds
            prediction['audio_sha256'] = track['audio_sha256']
            cache.write_text(json.dumps(prediction, indent=2)+'\n', encoding='utf-8')
        reference = json.loads((runtime.ROOT / track['reference']).read_text(encoding='utf-8'))
        basic_counts = []
        for detailed, labels, destination in ((False, ('kick','snare','hat'), by_class),
                                                (True, G7, detail_classes)):
            for label in labels:
                ref = [x['onset'] for x in reference if group(x['instrument'], detailed) == label]
                est = [x['onset'] for x in prediction['events'] if group(x['instrument'], detailed) == label]
                c = counts(ref, est)
                destination[label].append(c)
                if not detailed:
                    basic_counts.append(c)
        for label in ('high_tom','mid_tom','floor_tom'):
            individual_toms[label].append(counts([x['onset'] for x in reference if x['instrument']==label], [x['onset'] for x in prediction['events'] if x['instrument']==label]))
        track_score = scores(total(basic_counts))
        tracks.append({'id': track['id'], **track_score, 'elapsed_seconds': prediction['elapsed_seconds'], 'separation_seconds': prediction.get('separation_seconds',0.0), 'duration': prediction['duration']})
        print(track['id'], f"F1={track_score['f1']:.6f}", flush=True)
    classes = {label: scores(total(items)) for label, items in by_class.items()}
    detailed_scores = {label: scores(total(items)) for label, items in detail_classes.items()}
    micro = scores(total([v for items in by_class.values() for v in items]))
    mean = sum(x['f1'] for x in tracks)/len(tracks)
    minimum_tracks = 10 if set_name == 'drums_only' else 8
    coverage = len(tracks) >= minimum_tracks and (set_name != 'drums_only' or len({x['kit'] for x in manifest['tracks']}) >= 3)
    thresholds = (.85,.75,.80) if set_name == 'drums_only' else (.75,.65,.70)
    passed = coverage and micro['f1'] >= thresholds[0] and all(x['f1']>=thresholds[1] for x in classes.values()) and mean>=thresholds[2]
    g7 = coverage and all(x['reference']>=30 and x['f1']>=.60 for x in detailed_scores.values())
    report = {'set': set_name, 'model': 'adt-str 1.0.0 tau-0.8', 'device': runtime.device(),
              'manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
              'tolerance_seconds': .050, 'quantized': False, 'track_count': len(tracks),
              'micro': micro, 'per_class': classes, 'track_mean_f1': mean, 'tracks': tracks,
              'detail': detailed_scores, 'individual_toms': {x:scores(total(v)) for x,v in individual_toms.items()},
              'coverage': coverage, 'gate': 'PASS' if passed else 'FAIL',
              'G7': ('PASS' if g7 else 'FAIL') if set_name=='drums_only' else 'REPORT_ONLY', 'thresholds': list(thresholds)}
    report_dir = runtime.ROOT / 'evaluation/results'
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / f'{set_name}.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    from evaluation.table import markdown
    rendered = markdown(report)
    (report_dir / f'{set_name}.md').write_text(rendered, encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='tracks'}, indent=2), flush=True)
    print(rendered, flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--set', choices=('drums_only','band_mix'), required=True)
    parser.add_argument('--detail', action='store_true')
    args = parser.parse_args()
    result = evaluate(args.set, args.detail)
    decision = result['G7'] if args.detail and args.set=='drums_only' else result['gate']
    sys.exit(0 if decision=='PASS' else 1)
