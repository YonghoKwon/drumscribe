"""PDF grid evaluation; confirmation is forbidden without both frozen modules."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.scores.importer import read_pdf
from evaluation.real import grids, set_score
from scripts.round07_probe import BASE

SOURCE=Path('C:/Project/drumscribe/var/real')
OUT=runtime.VAR/'qa/round07/pdf'
PATTERNS={'shutdown':'*Shut_down_Lv{level}.pdf','cheongrok':'*청록_Lv{level}.pdf','gaehwa':'*개화_Lv{level}.pdf','pichailban':'*피차일반 Lv{level}.pdf'}
DEVELOPMENT=[('shutdown',1),('shutdown',2),('cheongrok',1),('cheongrok',2),('gaehwa',1),('gaehwa',2),('gaehwa',3)]


def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def evaluate(song,level,imported=None):
    path=next(BASE.glob(PATTERNS[song].format(level=level)))
    dest=OUT/song/f'lv{level}';dest.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter();score=read_pdf(path) if imported is None else imported
    write(dest/'import.json',score)
    reference_path=SOURCE/song/f'lv{level}.reference.json'
    row=dict(song=song,level=level,seconds=time.perf_counter()-started,bpm=score['bpm'],time_signature=score['time_signature'],
             written_measures=score['written_measure_count'],measures=len(score['bars']),
             duration_valid=sum(b['duration_valid'] for b in score['bars']),review_bars=sum(bool(b['review']) for b in score['bars']))
    if reference_path.exists():
        before=digest(reference_path);ref=json.loads(reference_path.read_text(encoding='utf-8'))
        # Reuse exactly evaluation.real's original exclusions and legacy policy.
        raw=[dict(instrument=h['instrument'],onset=ref['first_downbeat_seconds']+((b['number']-1)*16+h['tick'])*15/ref['bpm']) for b in score['bars'] for h in b['hits']]
        rr,pp=grids(ref,raw,ref['first_downbeat_seconds']+len(score['bars'])*240/ref['bpm'])
        row.update(reference_sha256=before,expected_bpm=ref['bpm'],expected_measures=ref['unfolded_total_measures'],
                   P1=score['bpm']==ref['bpm'] and score['time_signature']==ref['time_signature'] and len(score['bars'])==ref['unfolded_total_measures'],
                   P2=set_score(rr,pp),instruments={name:set_score({x for x in rr if x[2]==name},{x for x in pp if x[2]==name}) for name in sorted({x[2] for x in rr|pp})})
        write(dest/'differences.json',dict(missing=sorted(rr-pp),extra=sorted(pp-rr)))
        assert before==digest(reference_path)
    else:row.update(P1=None,P2=None,reason='frozen reference missing')
    write(dest/'metrics.json',row);print(json.dumps(row,ensure_ascii=False),flush=True)
    return row


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--development',action='store_true');p.add_argument('--missing',action='store_true');args=p.parse_args()
    pairs=DEVELOPMENT if args.development else [('shutdown',3),('cheongrok',3)] if args.missing else []
    if not pairs:p.error('Choose --development or --missing; confirmation only via the frozen E runner')
    write(OUT/('development.json' if args.development else 'missing.json'),[evaluate(*pair) for pair in pairs])
