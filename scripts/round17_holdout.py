"""Run once, after the implementation freeze and the independent PREP receipt."""
import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import traceback

from backend.app.scores.importer import read_pdf
from scripts.round14_common import load, sha, write
from scripts.round16_compare import ROOT
from scripts.round17_measure import measure


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('commit')
    frozen = parser.parse_args().commit
    if subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip() != frozen:
        parser.error('HEAD differs from frozen commit')
    subprocess.run(['git','diff','--quiet','HEAD','--','scripts','backend','frontend','tests'],check=True)
    marker = ROOT / 'ms3-holdout3-prep-done.json'
    manifest = load(marker)['sha256']
    out = Path('var/qa/round17')
    out.mkdir(exist_ok=True,parents=True)
    with (out/'holdout-start.txt').open('x',encoding='utf8') as receipt:
        receipt.write(f'{datetime.now().astimezone().isoformat()} {frozen} {sha(marker)}\n')
    refs = sorted((ROOT/'ms3-holdout3-ref').glob('*.reference.json'))
    if len(refs) != 3:
        raise ValueError('expected exactly three reference files')
    signed = {Path(k).name: v for k,v in manifest.items()}
    results = {}
    for reference in refs:
        key = reference.name.removesuffix('.reference.json')
        row = results[key] = {}
        try:
            if sha(reference) != signed[reference.name]:
                raise ValueError('reference hash mismatch')
            ref = load(reference)
            pdf = ROOT/'ms3-holdout3'/(key+'.pdf')
            expected = signed.get(pdf.name) or ref['source_pdf']['sha256']
            if sha(pdf) != expected:
                raise ValueError('PDF hash mismatch')
            row.update(pdf_sha256=expected,reference_sha256=signed[reference.name])
            score = read_pdf(pdf,retain_notation=True)
            write(out/(key+'-holdout.json'),score)
            row.update(measure(score,ref))
        except Exception:
            row['error'] = traceback.format_exc()
        write(out/'holdout-results.json',results)


if __name__ == '__main__':
    main()
