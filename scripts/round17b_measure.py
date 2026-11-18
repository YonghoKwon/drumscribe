"""Measure ROUND-17B development and the independently prepared fourth set."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from functools import partial
from pathlib import Path
import subprocess
import traceback

from backend.app.scores.importer import read_pdf
from scripts.round14_common import load, sha, write
from scripts.round17_development import ROOT, run, songs
from scripts.round17_legacy import edition, editions
from scripts.round17_measure import measure

OUT = Path('var/qa/round17b')


def third_set():
    for ref in sorted((ROOT/'ms3-holdout3-ref').glob('*.reference.json')):
        key = ref.name.removesuffix('.reference.json')
        yield key, ROOT/'ms3-holdout3'/(key+'.pdf'), ref


def holdout(frozen, out=OUT, folder="ms3-holdout4"):
    head = subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if frozen != head:
        raise ValueError('HEAD differs from the supplied freeze')
    status = subprocess.check_output(['git','status','--porcelain','--','scripts','backend','frontend','tests'],text=True)
    if status:
        raise ValueError('Implementation or comparator differs from the freeze')
    marker = ROOT/(folder+'-prep-done.json')
    manifest=load(marker)
    signed={Path(k).name:v for k,v in manifest['sha256'].items()}
    sources={Path(k).name:v for k,v in manifest.get('source_sha256',{}).items()}
    with (out/'holdout-start.txt').open('x',encoding='utf8') as receipt:
        receipt.write(f'{datetime.now().astimezone().isoformat()} {head} {sha(marker)}\n')
    results = {}
    refs = sorted((ROOT/(folder+'-ref')).glob('*.reference.json'))
    if len(refs)!=3:
        raise ValueError('expected exactly three prepared references')
    for ref in refs:
        key = ref.name.removesuffix('.reference.json')
        row = results[key] = {}
        try:
            if sha(ref)!=signed[ref.name]:
                raise ValueError('reference digest mismatch')
            reference = load(ref)
            pdf = ROOT/folder/(key+'.pdf')
            digest = sha(pdf)
            if digest!=reference['source_pdf']['sha256'] or digest!=sources.get(pdf.name,signed.get(pdf.name,digest)):
                raise ValueError('source digest mismatch')
            row.update(pdf_sha256=digest,reference_sha256=signed[ref.name])
            score = read_pdf(pdf,retain_notation=True)
            write(out/(key+'-holdout.json'),score)
            row.update(measure(score,reference))
        except Exception:
            row['error'] = traceback.format_exc()
        write(out/'holdout-results.json',results)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('set', choices=['dev','legacy','holdout'])
    parser.add_argument('--commit')
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    if args.set=='holdout':
        holdout(args.commit)
    else:
        with ProcessPoolExecutor(3) as pool:
            if args.set=='dev':
                rows = pool.map(partial(run,out=OUT),[*songs(),*third_set()])
                write(OUT/'dev.json',dict(rows))
            else:
                rows = pool.map(partial(edition,out=OUT),editions())
                write(OUT/'legacy.json',[r for r in rows if r])
