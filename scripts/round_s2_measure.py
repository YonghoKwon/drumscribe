"""ROUND-S2 evaluation. Sealed PDFs are accessed only by the pinned confirm command."""
import argparse
from datetime import datetime
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess
import time
import traceback
from unittest.mock import patch

import cv2
import pdfplumber

from backend.app.scores import scan
from scripts import round_s1_measure as prior
from scripts.round14_common import load, write, sha
from scripts.round_s2_symbols import compare

OUT = Path('var/qa/s2')
READY = prior.ROOT/'ms3-holdout12-prep-done.json'


def measure(task, diagnose=None):
    tag, key, original, reference, strength, seed, cache, audit = task
    cv2.setNumThreads(1)
    folder = OUT/tag/key/strength
    folder.mkdir(parents=True, exist_ok=True)
    row = dict(key=key, strength=strength, stages=[], symbols=[])
    ref = load(reference)
    row['expected'] = len(ref['play_order'])
    audit_seconds = 0.
    try:
        path = cache/'scan.pdf'
        if not path.exists():
            geometry = prior.raster_pdf(original, path, strength, seed)
            write(cache/'geometry.json', geometry)
        elif (cache/'geometry.json').exists():
            geometry = load(cache/'geometry.json')
        else:
            geometry = load(cache/'result.json')['geometry']
        original_adapter = scan.adapt_page
        def audited_adapter(page, *args, **kwargs):
            nonlocal audit_seconds
            result = original_adapter(page, *args, **kwargs)
            start = time.perf_counter()
            index = page.page_number-1
            row['symbols'].append(compare(vector.pages[index], result, geometry[index], prior.LEVELS[strength]['dpi']))
            audit_seconds += time.perf_counter()-start
            return result
        start = time.perf_counter()
        if audit:
            with pdfplumber.open(original) as vector, patch.object(scan, 'adapt_page', audited_adapter):
                score = prior.read_pdf(path, retain_notation=True, scan_timings=row['stages'])
        else:
            score = prior.read_pdf(path, retain_notation=True, scan_timings=row['stages'])
        row['elapsed'] = time.perf_counter()-start-audit_seconds
        if tag == 'confirm':
            write(folder/'score.json', score)
            row['sha256'] = sha(path)
        ev = prior.evaluate(score, ref)
        if diagnose:
            row.update(diagnose(score,ref,ev))
        row.update({k:ev[k] for k in ('p1','position_onset','performance','notation','total')})
        row.update(bpm=score['bpm'], bars=len(score['bars']), expected_bpm=ref.get('bpm'))
        measures = ref['measures']
        index = {m['source_bar']:n for n,m in enumerate(measures,1)}
        row['p1_components'] = dict(
            initial_tempo=score['bpm']==ref['bpm'],
            written_count=score['written_measure_count']==len(measures),
            unfolded_count=len(score['bars'])==len(ref['play_order']),
            order=score['unfolded_order']==[index[n] for n in ref['play_order']],
            meters=all(b['time_signature']==measures[b['source_measure']-1]['meter']
                       for b in score['bars'] if b['source_measure']<=len(measures)),
            read_tempi=[(b['number'],b.get('bpm',score['bpm'])) for i,b in enumerate(score['bars'])
                        if not i or b.get('bpm')!=score['bars'][i-1].get('bpm')],
            tempo_words=[(b['source_measure'],b['tempo_word']) for b in score['bars'] if b.get('tempo_word')],
            navigation={kind:sorted({b['source_measure'] for b in score['bars'] if b.get(kind)})
                        for kind in ('repeat_start','repeat_end','ending','dal_segno','segno')},
        )
        row['flagged_wrong'] = 0
        for i, b in enumerate(score['bars']):
            n = b['source_measure']
            correct = (i < row['expected'] and n <= len(ref['measures']) and
                       ref['measures'][n-1]['source_bar'] == ref['play_order'][i] and
                       ev['written_states'][n-1][1] == 'exact')
            row['flagged_wrong'] += bool(not correct and b['review'])
        row['silent'] = row['total']-row['notation']-row['flagged_wrong']
    except Exception:
        row['error'] = traceback.format_exc()
    write(folder/'result.json', row)
    return key, strength, row.get('position_onset'), row.get('error','').splitlines()[-1:]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('tag', choices=['before','after','real','confirm'])
    parser.add_argument('--commit')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--keys', nargs='+')
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.tag == 'real':
        prior.OUT = OUT
        import sys
        sys.argv[1:] = ['real']
        prior.main()
        return
    if args.tag == 'confirm':
        head = subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip()
        if not READY.is_file() or head != args.commit or subprocess.check_output(['git','status','--porcelain','--','backend','scripts']):
            raise RuntimeError('Confirmation requires preparation marker and pinned implementation')
        receipt = OUT/'confirmation.lock'
        if receipt.exists():
            raise FileExistsError(receipt)
        refs = sorted((prior.ROOT/'ms3-holdout12-ref').glob('*.reference.json'))
        assert len(refs) == 3
        rows = [(r.name.removesuffix('.reference.json'), prior.ROOT/'ms3-holdout12'/(r.name.removesuffix('.reference.json')+'.pdf'), r) for r in refs]
        tasks = [(args.tag,*r,level,1500+10*i,OUT/'confirm'/r[0]/level,False)
                 for i,r in enumerate(rows) for level in ('weak','medium')]
        for _, original, reference in rows:
            truth = load(reference)
            if not original.is_file() or not all(truth.get(k) for k in ('play_order','measures','bpm')):
                raise ValueError(f'Incomplete prepared pair {reference.name}')
        if any(task[-2].exists() for task in tasks):
            raise FileExistsError('Confirmation output already exists')
        with receipt.open('x', encoding='utf8') as lock:
            lock.write(head+'\n'+datetime.now().astimezone().isoformat()+'\n')
        for task in tasks:
            print(measure(task), flush=True)
        return
    rows = [*prior.development(), *prior.confirmation()]
    tasks = []
    for i,row in enumerate(rows):
        key = row[0]
        if args.keys and key not in args.keys:
            continue
        for level in prior.LEVELS:
            cache = prior.OUT/('dev' if i<33 else 'confirm')/key/level
            if not (cache/'scan.pdf').exists():
                cache = OUT/'development-rasters'/key/level
            tasks.append((args.tag,*row,level,1500+10*(i if i<33 else i-33),cache,True))
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(measure, tasks):
            print(result, flush=True)


if __name__ == '__main__':
    main()
