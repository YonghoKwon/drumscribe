"""One import and comparison per signed MS3 PDF. Reuse the import for the folder audit."""
import argparse
from collections import Counter
from datetime import datetime
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import traceback

from backend.app.scores.importer import bar_ticks, read_pdf
from scripts.round14_common import sha
from scripts.round16_compare import OUT, ROOT, evaluate, load, write


def grid(hits):
    result = Counter()
    for h in hits:
        if h.get('grace') or h.get('new_attack') is False:
            continue
        tick = h.get('written_tick')
        if tick is None:
            tick = Fraction(h['beat_fraction'])*4 if h.get('beat_fraction') is not None else h['tick']
        result[h['instrument'], Fraction(str(tick)).limit_denominator(960)] += 1
    return result


def compare_grid(score, ref):
    targets = ref['bars']
    order = ref.get('unfolded_order') or ref.get('play_order')
    total = ref.get('unfolded_total_measures', len(order) if order else len(targets))
    visits = []
    wrong = []
    unknown = []
    meters = tempi = True
    for i in range(max(len(score['bars']), total)):
        b = score['bars'][i] if i < len(score['bars']) else None
        target = targets[i] if i < len(targets) else None
        if b is None or i >= total:
            state = 'structure'
            meters = tempi = False
        elif target is None or target.get('number', i+1) != i+1:
            state = 'incomparable'
            meters = tempi = False
        else:
            meter = target.get('time_signature', ref.get('time_signature'))
            meters &= b['time_signature'] == meter
            tempi &= b.get('bpm',score['bpm']) == target.get('bpm',ref['bpm'])
            if order and b['source_measure'] != order[i] - min(order) + 1:
                state = 'structure'
            elif b['time_signature'] != meter:
                state = 'meter'
            else:
                state = 'exact' if grid(b['hits']) == grid(target['score_events'] if 'score_events' in target else target['hits']) else 'notes'
        visits.append(state)
        if b and not b['review'] and state != 'exact':
            (unknown if state == 'incomparable' else wrong).append(i+1)
    return dict(visits=dict(Counter(visits)), wrong_auto=wrong, unknown_auto=unknown,
                p1=dict(length=[len(score['bars']),total], meters=meters,tempi=tempi,initial=[score['bpm'],ref['bpm']]))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('commit')
    parser.add_argument('--pair',nargs=2,action='append',required=True,metavar=('PDF','REFERENCE'))
    args=parser.parse_args()
    commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    if commit!=args.commit or len(args.pair)!=3:parser.error('expected frozen HEAD and three pairs')
    subprocess.run(['git','diff','--quiet','HEAD','--','backend','frontend','scripts','tests'],check=True)
    marker=ROOT/'ms3-holdout-prep-done.json'
    signed=json.dumps(load(marker),ensure_ascii=False).lower()
    if len({Path(p).resolve() for p,_ in args.pair})!=3:parser.error('duplicate PDF')
    pairs=[]
    for p,r in args.pair:
        pdf,reference=Path(p),Path(r)
        digest,ref_digest=sha(pdf),sha(reference)
        if ref_digest not in signed:raise ValueError('unsigned reference')
        ref=load(reference)
        if digest not in signed and digest not in json.dumps(ref).lower():raise ValueError('unsigned PDF')
        pairs.append((pdf,ref,digest,ref_digest))
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'ms3-start.txt').open('x',encoding='utf8') as receipt:
        receipt.write(f'{datetime.now().astimezone().isoformat()} {commit} {sha(marker)}')
    rows=[]
    for pdf,ref,digest,ref_digest in pairs:
        row=dict(name=pdf.stem,pdf_sha256=digest,ref_sha256=ref_digest)
        try:
            score=read_pdf(pdf,retain_notation=True)
            write(OUT/(pdf.stem+'-sealed.json'),score)
            bars=score['bars']
            invalid=[b for b in bars if not b['duration_valid'] or Fraction(b['duration_quarters'])*4!=bar_ticks(b)]
            row.update(count=len(bars),invalid=len(invalid),unflagged=[b['number'] for b in invalid if not b['review']],
                       auto=sum(not b['review'] for b in bars),tempi=sorted({b.get('bpm',score['bpm']) for b in bars}),
                       meters=sorted({b['time_signature'] for b in bars}))
            row.update(evaluate(score,ref) if 'measures' in ref else compare_grid(score,ref))
        except Exception:
            row['error']=traceback.format_exc()
        rows.append(row)
        write(OUT/'ms3-holdout.json',rows)


if __name__=='__main__':
    main()
