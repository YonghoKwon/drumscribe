"""Repair report-only unknown HH granularity; verify frozen decisions unchanged.

No fitting, inference, candidate ranking or product setting change occurs here.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import ROOT,read,write,assess
from scripts.round03_candidates import original_toms
from backend.app.pipeline.details import reclassify_hats,hat_features,clean_toms

for side,level in [('selection',1),('holdout',2)]:
    path=ROOT/f'docs/verification/round-03-{side}.json';report=read(path)
    decision=dict(report['chosen'])
    for song in ('shutdown','cheongrok'):
        base=ROOT/'var/real'/song
        data=read(base/f'lv{level}/{"fix-final" if song=="shutdown" else "baseline"}/result.json')
        source=base/f'{"api-fix" if song=="shutdown" else "baseline-api"}/jobs'/data['state']['id']/'separated/drums.wav'
        reference=read(base/f'lv{level}.reference.json');primary=read(base/f'lv{level}/round03-primary.json')['events']
        features=hat_features(source,data['raw']['events'])
        def update(summary,events):
            key=f'{song}-lv{level}';old=summary['real'][key]
            new=assess(reference,{**data['raw'],'events':events})
            assert all(new['grid_f1'][k]==v for k,v in old['grid_f1'].items() if v['reference']), 'Supported class changed'
            summary['real'][key]=new
        update(report['baseline'],data['raw']['events'])
        chosen_hat=reclassify_hats(data['raw']['events'],decision['hats'],primary=primary,features=features)
        chosen=clean_toms(source,original_toms(chosen_hat),decision['toms'])
        update(report['selected'],chosen)
        if side=='selection':
            for method,summary in report['hat_candidates'].items():
                update(summary,reclassify_hats(data['raw']['events'],method,primary=primary,features=features))
            for method,summary in report['tom_candidates'].items():
                update(summary,clean_toms(source,original_toms(chosen_hat),method))
    assert report['chosen']==decision
    report['self_review']='Corrected report-only all_micro/partition metrics for ROUND-02 generic HH references to preserve its existing family contract. All supported-class metrics, selection vector/objective, frozen decisions and product configuration are unchanged. No confirmation reselection.'
    write(path,report)
print('Frozen decisions and supported-class metrics unchanged; generic HH aggregate reporting corrected')
