"""CPU synthetic suite. The confirm ledger is committed before the one-shot run."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from scripts.round10_measure import pairs, stats, nearest
from scripts.round10_common import ROOT, SEEDS_C, SEEDS_D, write, read
from scripts.round10_synthetic import generate_performance

OUT = ROOT / 'var/qa/round-t3'


def judgement(case, hits):
    truth = sorted(t for t, _, _ in case['sounds'])
    matched = pairs(truth, [h['time'] for h in hits])
    errors, correct = [], 0
    for i, j in matched:
        phase = (truth[i] - 2) * case['bpm'] / 60
        ms = (phase - nearest(phase * 4) / 4) * 60000 / case['bpm']
        status = 'ok' if abs(ms) <= min(40, .18 * 15000 / case['bpm']) else 'early' if ms < 0 else 'late'
        errors.append(abs(hits[j]['offset_ms'] - ms))
        correct += hits[j]['status'] == status
    return dict(**stats(errors), agreement=correct/(len(truth)+len(hits)-len(matched)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['base', 'tune', 'confirm'])
    parser.add_argument('--checkout', type=Path, default=ROOT)
    args = parser.parse_args()
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    seeds = SEEDS_C + SEEDS_D
    dest = OUT / args.stage
    if args.stage == 'confirm':
        ledger = ROOT / 'docs/ai/progress/ROUND-T3-seeds.json'
        committed = subprocess.check_output(['git','show','HEAD:docs/ai/progress/ROUND-T3-seeds.json'])
        assert json.loads(committed) == read(ledger)
        freeze = read(ledger)['frozen_commit']
        subprocess.run(['git','diff','--exit-code',freeze,'--','frontend','scripts','tests'],check=True)
        assert args.checkout.resolve() == ROOT
        seeds = read(ledger)['seeds']
        assert len(set(seeds)) == 6 and not set(seeds).intersection(SEEDS_C+SEEDS_D)
    dest.mkdir(parents=True, exist_ok=args.stage != 'confirm')
    rows = []
    for seed in seeds:
        for rate in [44100, 48000]:
            case = generate_performance(seed, rate)
            pcm = dest / 'synthetic.f32'
            case['pcm'].tofile(pcm)
            last = case['clocks'][-1]
            manifest = dict(rate=rate, start=2, end=last['start']+240/last['bpm'], pcm=str(pcm),
                            **{k:case[k] for k in ['bpm','clocks','events','clicks']})
            write(dest/'input.json', manifest)
            result = dest / f'{seed}-{rate}.json'
            subprocess.run(['node', 'scripts/round_t3_bpm.mjs', dest/'input.json', args.checkout, args.stage, result], check=True)
            data = read(result)
            rows.append(dict(seed=seed, rate=rate, segments=data['segments'], **judgement(case, data['target'])))
            write(dest/'metrics.json', rows)
            print(seed, rate, max(s['max'] for s in data['segments']), flush=True)


if __name__ == '__main__':
    main()
