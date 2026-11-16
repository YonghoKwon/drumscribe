"""Compare real deterministic training replay across a detached process restart."""
import argparse
import json
from training.common import ROOT, read, write, digest


def rows(path):
    result={}
    for line in (ROOT/path).read_text(encoding='utf-8',errors='replace').splitlines():
        try:
            value=json.loads(line)
            if 'step' in value and 'loss' in value:result[value['step']]=value
        except ValueError:pass
    return result


def main(action):
    proof=ROOT/'docs/verification/round-04-resume.json'
    if action=='before':
        import torch
        process=read(ROOT/'var/logs/finetune/round04-process.json')
        path=ROOT/'var/models/finetune/run/last.pt'
        state=torch.load(path,map_location='cpu',weights_only=False,mmap=True)['state']
        printed=rows(process['log'])
        expected={str(k):v['loss'] for k,v in printed.items() if state['step']<k<=state['step']+100}
        if not expected:raise RuntimeError('Need at least one printed step after checkpoint for replay proof')
        write(proof,dict(checkpoint_step=state['step'],checkpoint_sha256=digest(path),
              baseline_nll=state['baseline_nll'],best_nll=state['best_nll'],before_log=process['log'],expected_replayed_losses=expected,
              resumed=False,PASS=False))
    else:
        report=read(proof);process=read(ROOT/'var/logs/finetune/round04-process.json')
        actual=rows(process['log']);expected=report['expected_replayed_losses']
        missing=[k for k in expected if int(k) not in actual]
        if missing:raise RuntimeError('Replay still running, missing steps:'+','.join(missing))
        mismatches={k:dict(before=v,after=actual[int(k)]['loss']) for k,v in expected.items() if actual[int(k)]['loss']!=v}
        report.update(after_log=process['log'],resumed=True,compared_steps=len(expected),mismatches=mismatches,PASS=not mismatches)
        write(proof,report);print(report,flush=True)
        if mismatches:raise RuntimeError('Training replay was not bit-exact; do not claim reproducible continuation')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['before','after']);a=p.parse_args();main(a.action)
