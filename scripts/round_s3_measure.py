"""Measure development rasters and admit one sealed evaluation at a pinned commit."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path
import subprocess

from scripts import round_s2_measure as s2
from scripts.round14_common import load, sha, write

OUT = Path('var/qa/s3')
ROOT = s2.prior.ROOT


def measure(task):
    s2.OUT = OUT
    return s2.measure(task, breakdown)


def breakdown(score, ref, evaluation):
    by_bar = {b['source_measure']: b for b in score['bars']}
    causes = Counter(state[1] for state in evaluation['written_states'])
    invalid = [n for n,b in by_bar.items() if not b['duration_valid']]
    return dict(written_causes=dict(causes), invalid_voice_bars=sorted(invalid))


def pairs(group):
    refs = sorted((ROOT / (group + '-ref')).glob('*.reference.json'))
    if len(refs) != 3:
        raise ValueError(f'Incomplete group {group}')
    for ref in refs:
        key = ref.name.removesuffix('.reference.json')
        yield key, ROOT / group / (key + '.pdf'), ref


def development(tag, keys):
    rows = [*s2.prior.development(), *s2.prior.confirmation(), *pairs('ms3-holdout12')]
    for i, row in enumerate(rows):
        key = row[0]
        if keys and key not in keys:
            continue
        for level in s2.prior.LEVELS:
            caches = [s2.prior.OUT / ('dev' if i < 33 else 'confirm'),
                      s2.OUT / ('confirm' if i >= 39 else 'development-rasters')]
            cache = next((d/key/level for d in caches if (d/key/level/'scan.pdf').is_file()),
                         OUT/'development-rasters'/key/level)
            seed = 1500 + 10 * (i if i < 33 else i-33 if i < 39 else i-39)
            yield tag, *row, level, seed, cache, True


def confirm(commit):
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    if head != commit or subprocess.check_output(['git', 'status', '--porcelain', '--', 'backend', 'scripts']):
        raise ValueError('Clean pinned implementation required')
    marker = ROOT/'ms3-holdout13-prep-done.json'
    if not marker.is_file():
        raise FileNotFoundError(marker)
    manifest = load(marker)
    rows = list(pairs('ms3-holdout13'))
    for _, pdf, ref in rows:
        if sha(ref) != manifest['sha256'][ref.relative_to(ROOT).as_posix()]:
            raise ValueError(f'Preparation hash mismatch {ref.name}')
        source = load(ref)['source_pdf']
        if source['filename'] != pdf.name or sha(pdf) != source['sha256']:
            raise ValueError(f'Preparation hash mismatch {pdf.name}')
    if (OUT/'confirm').exists():
        raise FileExistsError(OUT/'confirm')
    with (OUT/'confirmation.lock').open('x', encoding='utf8') as lock:
        lock.write(f'{head}\n{datetime.now().astimezone().isoformat()}\n{sha(marker)}\n')
    write(OUT/'prep.json', manifest)
    for i, row in enumerate(rows):
        for level in ('weak', 'medium'):
            print(measure(('confirm', *row, level, 1500+10*i, OUT/'confirm'/row[0]/level, False)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('tag', choices=['before', 'trial', 'after', 'real', 'confirm'])
    parser.add_argument('--keys', nargs='+')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--commit')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True, parents=True)
    if args.tag == 'confirm':
        confirm(args.commit)
    elif args.tag == 'real':
        import sys
        s2.prior.OUT = OUT
        sys.argv[1:] = ['real']
        s2.prior.main()
    else:
        with ProcessPoolExecutor(args.workers) as pool:
            for result in pool.map(measure, development(args.tag, args.keys)):
                print(result, flush=True)
