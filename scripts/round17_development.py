"""Development corpus only. The independently sealed third set is absent."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from backend.app.scores.importer import read_pdf
from scripts.round14_common import load, write
from scripts.round16_compare import development, ROOT
from scripts.round17_measure import measure

OUT = Path('var/qa/round17')


def songs():
    yield from development()
    for folder in ('ms3-holdout','ms3-holdout2'):
        for reference in sorted((ROOT/(folder+'-ref')).glob('*.reference.json')):
            key = reference.name.removesuffix('.reference.json')
            yield key, ROOT/folder/(key+'.pdf'), reference


def run(row, out=OUT):
    key, pdf, reference = row
    score = read_pdf(pdf,retain_notation=True)
    write(out/(key+'.json'),score)
    return key, measure(score,load(reference))


if __name__ == '__main__':
    with ProcessPoolExecutor(3) as pool:
        write(OUT/'dev.json',dict(pool.map(run,songs())))
