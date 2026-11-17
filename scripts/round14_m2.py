"""One-time M2, only after frozen implementation and PREP completion.

Evaluate already frozen predictions. Never re-import PDFs or select a mapping.
The exclusive started record seals off every subsequent execution attempt.
"""
from datetime import datetime,timezone
from pathlib import Path
import subprocess
from scripts.round14_common import OUT,FILES,load,write,sha
from scripts.round11_measure import metric

DONE=Path('C:/Project/drumscribe/var/real/talkfile-prep-done.json')
REFERENCES=Path('C:/Project/drumscribe/var/real/talkfile-ref')


def main():
    freeze=load(OUT/'freeze.json');commit=freeze['implementation_commit']
    head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    subprocess.run(['git','merge-base','--is-ancestor',commit,head],check=True)
    allowed={'docs/ai/progress/ROUND-14.md','docs/ai/results/ROUND-14.md'}
    for line in subprocess.check_output(['git','status','--porcelain'],text=True).splitlines():
        assert line[3:] in allowed,'Uncommitted implementation change'
    subprocess.run(['git','diff','--exit-code',commit,'--','.',
        ':(exclude)docs/ai/progress/ROUND-14.md',':(exclude)docs/ai/results/ROUND-14.md'],check=True)
    assert DONE.is_file(),'PREP not complete; references remain sealed'
    for key in FILES:assert sha(OUT/'final'/f'{key}.score.json')==freeze['predictions'][key]
    for path,expected in freeze['implementation_files'].items():assert sha(Path(path))==expected
    assert all(r['M3'] for r in load(OUT/'browser/results.json')['rows'])
    assert len(load(OUT/'regression-after.json'))==36
    started=dict(started_at=datetime.now(timezone.utc).isoformat(),one_time=True,
                 implementation_commit=commit,head_at_comparison=head,done_sha256=sha(DONE))
    with (OUT/'m2.started.json').open('x',encoding='utf-8') as stream:
        import json
        json.dump(started,stream,indent=2)
    done=load(DONE);report={**started,'prep_done':done,'rows':[]};write(OUT/'m2.json',report)
    for key,name in FILES.items():
        path=REFERENCES/f'{key}.reference.json'
        try:
            reference_sha=sha(path);reference=load(path)
            score=load(OUT/'final'/f'{key}.score.json')
            result=metric(score,reference)
            row=dict(key=key,file=name,reference_sha256=reference_sha,prediction_sha256=freeze['predictions'][key],**result)
            row['reference_P1']={k:reference.get(k) for k in ('bpm','time_signature','unfolded_total_measures')}
            row['M2']=row['P1'] and row['P2']['f1'] is not None and row['P2']['f1']>=.95
            row['exclusions']=sum(bool(h.get('uncertain') or h.get('exclude_from_grid')) for b in reference['bars'] for h in b['hits'])
            assert sha(path)==reference_sha
        except Exception as exc:row=dict(key=key,file=name,M2=False,error=repr(exc))
        report['rows'].append(row);write(OUT/'m2.json',report);print(row,flush=True)
    report['finished_at']=datetime.now(timezone.utc).isoformat();write(OUT/'m2.json',report)


if __name__=='__main__':main()
