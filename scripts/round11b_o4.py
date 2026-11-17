"""Exactly one sealed-reference comparison after a clean implementation freeze.

Read predictions already frozen by O2. Never re-import or alter implementation
after revealing the references. The atomic started record prevents retries.
"""
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import subprocess
from scripts.round11b_measure import OUT
from scripts.round11_measure import metric
from scripts.round11_probe import write

DONE=Path('C:/Project/drumscribe/var/real/neoreul-prep-done.json')
REFERENCES=Path('C:/Project/drumscribe/var/real/neoreul')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    freeze=json.loads((OUT/'freeze.json').read_text(encoding='utf-8'))
    head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    frozen=freeze['implementation_commit']
    subprocess.run(['git','merge-base','--is-ancestor',frozen,head],check=True)
    subprocess.run(['git','diff','--exit-code',frozen,'--','.',
                    ':(exclude)docs/ai/progress/ROUND-11B.md',':(exclude)docs/ai/results/ROUND-11B.md'],check=True)
    status=subprocess.check_output(['git','status','--porcelain'],text=True)
    allowed={'docs/ai/progress/ROUND-11B.md','docs/ai/results/ROUND-11B.md'}
    assert all(line[3:] in allowed for line in status.splitlines()),'Implementation has uncommitted changes'
    assert DONE.is_file(),'PREP not complete: references remain sealed'
    for i in (1,2):assert sha(OUT/'real'/f'file-{i}.score.json')==freeze['predictions'][str(i)]
    started=dict(started_at=datetime.now(timezone.utc).isoformat(),implementation_commit=frozen,head_at_comparison=head,done_sha256=sha(DONE),one_time=True)
    with (OUT/'o4.started.json').open('x',encoding='utf-8') as stream:json.dump(started,stream,indent=2)
    done=json.loads(DONE.read_text(encoding='utf-8'))
    report={**started,'prep_done':done,'rows':[]}
    write(OUT/'o4.json',report)
    for i,name in ((1,'normal'),(2,'easy')):
        path=REFERENCES/f'{name}.reference.json'
        try:
            ref_hash=sha(path);ref=json.loads(path.read_text(encoding='utf-8'))
            score=json.loads((OUT/'real'/f'file-{i}.score.json').read_text(encoding='utf-8'))
            result=metric(score,ref)
            row=dict(file=name,reference_sha256=ref_hash,prediction_sha256=freeze['predictions'][str(i)],**result)
            row['O4']=row['P1'] and row['P2']['f1'] is not None and row['P2']['f1']>=.95
            row['reference_exclusions']=sum(bool(h.get('uncertain') or h.get('exclude_from_grid')) for b in ref['bars'] for h in b['hits'])
            assert ref_hash==sha(path),'Reference changed during the single comparison'
        except Exception as exc:row=dict(file=name,O4=False,error=repr(exc))
        report['rows'].append(row);write(OUT/'o4.json',report);print(row,flush=True)
    report['finished_at']=datetime.now(timezone.utc).isoformat();write(OUT/'o4.json',report)


if __name__=='__main__':main()
