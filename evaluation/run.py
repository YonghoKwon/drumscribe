"""One command, fixed manifests, raw onset scores and immutable gate thresholds."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import subprocess
import time
from backend.app import runtime
from backend.app.notation.instruments import G7, group
from backend.app.pipeline.transcribe import transcribe, PREPROCESSING, inference_signature
from evaluation.cache import cache_directory
from evaluation.integrity import reference_hash_matches
from evaluation.metrics.onsets import counts, scores, total
from evaluation.metrics.diagnostics import confusion
from evaluation.metrics.summary import event_counts, aggregate


def evaluate(set_name, detail=False, cache_only=False):
    manifest_path = runtime.ROOT / f'evaluation/datasets/{set_name}.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    frozen_paths = [manifest_path.relative_to(runtime.ROOT).as_posix(),
                    *(track['reference'] for track in manifest['tracks'])]
    # The preparation scripts cannot start inference. This consumer also enforces
    # the commit barrier, including untracked references and unstaged edits.
    subprocess.run(['git', 'ls-files', '--error-unmatch', '--', *frozen_paths],
                   cwd=runtime.ROOT, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', *frozen_paths],
                   cwd=runtime.ROOT, check=True)
    if len({x['id'] for x in manifest['tracks']}) != len(manifest['tracks']):
        raise RuntimeError('Evaluation IDs must be globally unique')
    is_drums = set_name.startswith('drums_only')
    output = cache_directory(manifest, set_name)
    output.mkdir(parents=True, exist_ok=True)
    by_class = defaultdict(list)
    detail_classes = defaultdict(list)
    individual_toms = defaultdict(list)
    tracks = []
    velocity_tracks = []
    matrices = {key: defaultdict(Counter) for key in ('basic', 'detail')}
    for track in manifest['tracks']:
        cache = output / (track['id'] + '.json')
        if cache.exists():
            prediction = json.loads(cache.read_text(encoding='utf-8'))
            if prediction.get('audio_sha256') != track['audio_sha256']:
                raise RuntimeError('Cached predictions belong to a different audio file')
            if prediction.get('model') != 'adt-str 1.0.0' or prediction.get('variant') != 'setting-tau-0.8':
                raise RuntimeError('Cached predictions belong to a different transcription model')
            if prediction.get('preprocessing') != PREPROCESSING:
                raise RuntimeError('Cached predictions belong to a different preprocessing configuration')
            if prediction.get('inference') != inference_signature():
                raise RuntimeError('Cached predictions belong to a different inference strategy')
        else:
            if cache_only:
                raise RuntimeError('Cache-only comparison is missing frozen original predictions: ' + track['id'])
            path = runtime.ROOT / track['audio']
            if hashlib.sha256(path.read_bytes()).hexdigest() != track['audio_sha256']:
                raise RuntimeError('Frozen audio hash mismatch')
            if not is_drums:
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
        if track.get('reference_sha256') and not reference_hash_matches(runtime.ROOT / track['reference'],track['reference_sha256']):
            raise RuntimeError('Frozen reference hash mismatch')
        velocity_counts = event_counts([e for e in reference if e['velocity'] >= 32], prediction['events'])
        velocity_tracks.append(velocity_counts)
        for key in matrices:
            for row, columns in confusion(reference, prediction['events'], detail=(key == 'detail')).items():
                matrices[key][row].update(columns)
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
        tracks.append({'id': track['id'], **track_score,
                       'reference_velocity_ge_32': scores(total(velocity_counts['per_class'].values())),
                       'elapsed_seconds': prediction['elapsed_seconds'], 'separation_seconds': prediction.get('separation_seconds',0.0), 'duration': prediction['duration']})
        print(track['id'], f"F1={track_score['f1']:.6f}", flush=True)
    classes = {label: scores(total(items)) for label, items in by_class.items()}
    detailed_scores = {label: scores(total(items)) for label, items in detail_classes.items()}
    micro = scores(total([v for items in by_class.values() for v in items]))
    mean = sum(x['f1'] for x in tracks)/len(tracks)
    minimum_tracks = 10 if is_drums else 8
    coverage = len(tracks) >= minimum_tracks and (not is_drums or len({x['kit'] for x in manifest['tracks']}) >= 3)
    if manifest.get('cache_set') == 'drums_only_fix_a':
        kit_counts = Counter(x['kit'] for x in manifest['tracks'])
        coverage = coverage and len(kit_counts) == 5 and min(kit_counts.values()) >= 4
    thresholds = (.85,.75,.80) if is_drums else (.75,.65,.70)
    passed = coverage and micro['f1'] >= thresholds[0] and all(x['f1']>=thresholds[1] for x in classes.values()) and mean>=thresholds[2]
    g7 = coverage and all(x['reference']>=30 and x['f1']>=.60 for x in detailed_scores.values())
    report = {'set': set_name, 'model': 'adt-str 1.0.0 tau-0.8', 'device': runtime.device(),
              'preprocessing': dict(PREPROCESSING), 'cache_directory': output.relative_to(runtime.ROOT).as_posix(),
              'inference':inference_signature(),
              'manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
              'tolerance_seconds': .050, 'quantized': False, 'track_count': len(tracks),
              'micro': micro, 'per_class': classes, 'track_mean_f1': mean, 'tracks': tracks,
              'detail': detailed_scores, 'individual_toms': {x:scores(total(v)) for x,v in individual_toms.items()},
              'coverage': coverage, 'gate': 'PASS' if passed else 'FAIL',
              'G7': ('PASS' if g7 else 'FAIL') if is_drums else 'REPORT_ONLY', 'thresholds': list(thresholds),
              'reference_velocity_ge_32': aggregate(velocity_tracks),
              'confusion': {key: {r: dict(c) for r,c in matrix.items()} for key,matrix in matrices.items()},
              'confusion_policy': 'Diagnostic only: reserve same-class matches, then pair residual cross-class onsets chronologically within the same +/-50ms window; no_prediction/no_reference are unmatched. Does not change scored matches.'}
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
    # Redirected Windows stdout can default to cp949; render the report in UTF-8
    # so an encoding error cannot mask the real gate exit code.
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser()
    parser.add_argument('--set', choices=('drums_only','band_mix','drums_only_v1','band_mix_v1',
                                         'drums_only_v1_remapped','band_mix_v1_remapped'), required=True)
    parser.add_argument('--detail', action='store_true')
    parser.add_argument('--cache-only', action='store_true', help='Forbid inference; compare original cached predictions only')
    args = parser.parse_args()
    result = evaluate(args.set, args.detail, args.cache_only)
    decision = result['G7'] if args.detail and args.set.startswith('drums_only') else result['gate']
    sys.exit(0 if decision=='PASS' else 1)
