"""Compare the pinned ADT sampler with incremental inference on identical WAV inputs.

python -m scripts.round_t2_speed --device cpu --seconds 30 --output var/t2.json FILE ...
"""
import argparse
from collections import defaultdict
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch


def measure(path, incremental, helper):
    from backend.app.pipeline import adt_decode, details, toms, transcribe
    import torch

    sequences = []
    timings = dict(model=0., waveform=0., toms=0., hats=0.)
    decode = helper.tokenizer.decode

    def synchronize():
        if helper.device.type == 'cuda':
            torch.cuda.synchronize(helper.device)

    def timed(original, stage):
        def run(*args, **kwargs):
            synchronize()
            start = perf_counter()
            result = original(*args, **kwargs)
            synchronize()
            timings[stage] += perf_counter() - start
            return result
        return run

    def capture(tokens):
        # Padding after the first EOS depends on the longest batch companion.
        seq = tokens.tolist()
        if helper.tokenizer.EOS_token in seq:
            seq = seq[:seq.index(helper.tokenizer.EOS_token) + 1]
        sequences.append(hashlib.sha256(bytes(str(seq), 'ascii')).hexdigest())
        return decode(tokens)

    with ExitStack() as stack:
        # Quiet-intro recovery uses the native sampler in either mode.
        for owner in ([helper.model, adt_decode] if incremental else [helper.model]):
            stack.enter_context(patch.object(owner, 'sample', timed(owner.sample, 'model')))
        for stage, owner, name in (
            ('waveform', helper, '_prepare_waveform'), ('waveform', transcribe, 'normalize_peak'),
            ('toms', toms, 'centroids'), ('toms', toms, 'reassign'),
            ('hats', details, 'hat_features'), ('hats', details, 'reclassify_hats'),
        ):
            stack.enter_context(patch.object(owner, name, timed(getattr(owner, name), stage)))
        stack.enter_context(patch.object(helper.tokenizer, 'decode', capture))
        synchronize()
        start = perf_counter()
        result = transcribe.transcribe(path, incremental=incremental)
        synchronize()
        total = perf_counter() - start
    timings['other'] = total - sum(timings.values())
    timings['transcribe'] = total
    return result['events'], sequences, timings


def compare(reference, predicted):
    from scripts.round_t1_real import evaluate, UNIT

    def group(events):
        grouped = defaultdict(list)
        for e in events:
            grouped[e['instrument'], e['velocity']].append(round(e['onset'] * UNIT))
        return grouped
    a, b = map(group, (reference, predicted))
    hits = 0
    for key, onsets in a.items():
        other = sorted(b[key])
        j = 0
        for onset in sorted(onsets):
            while j < len(other) and other[j] < onset - 1_000_000:
                j += 1
            if j < len(other) and other[j] <= onset + 1_000_000:
                hits += 1
                j += 1
    def rows(events):
        return [(round(e['onset'] * UNIT), e['instrument']) for e in events]
    n = max(len(reference), len(predicted))
    return dict(matches=hits, reference=len(reference), predicted=len(predicted),
                rate=hits/n if n else 1., group=evaluate(rows(reference), rows(predicted),
                                                         align=False)['micro'])


def main():
    from scripts.round_t1_real import combine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+', type=Path)
    parser.add_argument('--device', choices=['cpu', 'cuda'], required=True)
    parser.add_argument('--seconds', type=int, help='Limit each input to its prefix')
    parser.add_argument('--threads', type=int, default=4)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.seconds is not None and args.seconds <= 0:
        parser.error('--seconds must be positive')
    if args.device == 'cpu':
        os.environ['CUDA_VISIBLE_DEVICES'] = ''
    from backend.app import runtime
    from backend.app.pipeline.transcribe import model
    import soundfile as sf
    import torch

    if runtime.device() != args.device:
        parser.error(f'{args.device} unavailable')
    torch.set_num_threads(args.threads)
    from backend.app.pipeline.transcribe import inference_signature
    if inference_signature()['strategy'] == 'family_composition':
        parser.error('Select a single ADT checkpoint to compare decoding methods')
    helper = model()
    report = dict(device=args.device, threads=args.threads, tracks=[])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=runtime.VAR / 'tmp') as temp:
        for idx, source in enumerate(args.files):
            with sf.SoundFile(source) as f:
                frames = f.read(args.seconds*f.samplerate if args.seconds else -1,
                                dtype='float32', always_2d=True)
                sr = f.samplerate
            clip = Path(temp) / 'clip.wav'
            sf.write(clip, frames, sr, subtype='FLOAT')
            runs = {mode: measure(clip, mode, helper) for mode in
                    ((False, True) if idx % 2 == 0 else (True, False))}
            a, x, baseline = runs[False]
            b, y, optimized = runs[True]
            chunks = max(len(x), len(y))
            same = sum(i == j for i, j in zip(x, y))
            row = dict(source=str(source), seconds=len(frames)/sr, main=baseline,
                       optimized=optimized, speed_ratio=optimized['transcribe']/baseline['transcribe'],
                       identical_chunks=same, chunks=chunks, events=compare(a, b))
            report['tracks'].append(row)
            tracks = report['tracks']
            chunks_total = sum(t['chunks'] for t in tracks)
            report['summary'] = dict(
                chunks=chunks_total,
                token_rate=sum(t['identical_chunks'] for t in tracks)/chunks_total if chunks_total else None,
                min_event_rate=min(t['events']['rate'] for t in tracks),
                group=combine(t['events']['group'] for t in tracks),
                speed_ratio=sum(t['optimized']['transcribe'] for t in tracks) /
                            sum(t['main']['transcribe'] for t in tracks))
            args.output.write_text(json.dumps(report, indent=2), encoding='utf-8')
            print(idx+1, source.name, same, chunks, row['events']['rate'], flush=True)


if __name__ == '__main__':
    main()
