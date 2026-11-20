"""Evaluate both committed engines on identical ROUND-T3 PCM and trace definitions."""
import argparse
import json
import os
import subprocess

from scripts.round09_common import ROOT, SEEDS_C, SEEDS_D, read, write
from scripts.round10_synthetic import generate_performance
from scripts.round_t3_bpm import judgement

OUT = ROOT / 'var/qa/round-t3b'
LEDGER = 'docs/ai/progress/ROUND-T3B-seeds.json'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['tune', 'confirm'])
    args = parser.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    baseline = OUT / 'main'
    seeds = SEEDS_C + SEEDS_D
    if args.stage == 'confirm':
        ledger = json.loads(subprocess.check_output(['git', 'show', 'HEAD:' + LEDGER]))
        assert ledger == read(ROOT / LEDGER)
        baseline_ref = ledger['baseline_commit']
        subprocess.run(['git', 'diff', '--exit-code', ledger['frozen_commit'], '--',
                        'frontend', 'scripts', 'tests'], check=True)
        seeds = ledger['seeds']
        previous = read(ROOT / 'docs/ai/progress/ROUND-T3-seeds.json')['seeds']
        assert len(set(seeds)) == 6 and not set(seeds).intersection((*SEEDS_C, *SEEDS_D, *previous))
    else:
        baseline_ref = '07d3689^'
    for name in ('live-engine.mjs', 'timing-engine.mjs', 'performance-engine.mjs', 'display-tempo.mjs'):
        expected = subprocess.check_output(['git', 'show', f'{baseline_ref}:frontend/{name}'])
        assert (baseline / 'frontend' / name).read_bytes().replace(b'\r\n', b'\n') == expected.replace(b'\r\n', b'\n')
    dest = OUT / args.stage
    dest.mkdir(parents=True, exist_ok=args.stage == 'tune')
    for label in ('main', 'feature'):
        (dest / label).mkdir(exist_ok=args.stage == 'tune')
    rows = []
    for seed in seeds:
        for rate in [44100, 48000]:
            case = generate_performance(seed, rate)
            if args.stage == 'tune' and rate == 44100:
                write(OUT / f'gold-{seed}.json', {k: case[k] for k in ('clocks', 'gold', 'sounds', 'bpm')})
            pcm = dest / 'synthetic.f32'
            case['pcm'].tofile(pcm)
            last = case['clocks'][-1]
            manifest = dict(rate=rate, start=2, end=last['start']+240/last['bpm'], pcm=str(pcm),
                            **{k: case[k] for k in ('bpm', 'clocks', 'events', 'clicks')})
            write(dest / 'input.json', manifest)
            for label, checkout in [('main', baseline), ('feature', ROOT)]:
                path = dest / label / f'{seed}-{rate}.json'
                subprocess.run(['node', 'scripts/round_t3_bpm.mjs', dest / 'input.json', checkout,
                                'display', path], check=True)
                data = read(path)
                rows.append(dict(label=label, seed=seed, rate=rate, segments=data['segments'],
                                 **judgement(case, data['target'])))
            write(dest / 'metrics.json', rows)
            print(seed, rate, flush=True)


if __name__ == '__main__':
    main()
