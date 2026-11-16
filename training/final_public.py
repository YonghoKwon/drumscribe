"""One frozen public evaluation round for one selected model; serial GPU."""
from collections import defaultdict
from pathlib import Path
import os
from training.common import ROOT, CONFIG, read, write, assert_idle


def main():
    import torch
    cfg=read(CONFIG);torch.cuda.set_per_process_memory_fraction(cfg['cuda_allocator_limit_gib']*1024**3/torch.cuda.get_device_properties(0).total_memory)
    from evaluation.run import evaluate
    from evaluation.g8 import evaluate as g8
    from evaluation.cache import cache_directory
    from evaluation.velocity import recall_bands
    from backend.app.pipeline.transcribe import inference_signature
    from training.memory import check
    mode=os.environ['DRUMSCRIBE_TRANSCRIBER'];result={}
    for name in ('drums_only','band_mix'):
        assert_idle();result[name]=evaluate(name)
        totals=defaultdict(lambda:dict(tp=0,reference=0))
        manifest=read(ROOT/f'evaluation/datasets/{name}.json')
        for track in manifest['tracks']:
            pred=read(cache_directory(manifest,name)/(track['id']+'.json'))
            for key,count in recall_bands(read(ROOT/track['reference']),pred['events']).items():
                totals[key]['tp']+=count['tp'];totals[key]['reference']+=count['reference']
        result[name]['velocity_bands']={key:{**v,'recall':v['tp']/v['reference'] if v['reference'] else None} for key,v in totals.items()}
        print('Windows dedicated VRAM',check(cfg),flush=True)
    assert_idle();result['g8']=g8(ROOT/f'docs/verification/round-04-g8-{mode}.json')
    result['inference']=inference_signature()
    write(ROOT/f'docs/verification/round-04-public-{mode}.json',result)
    print('Completed frozen public round',mode,flush=True)


if __name__=='__main__':main()
