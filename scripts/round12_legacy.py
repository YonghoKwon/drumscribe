"""Replay original previous-round PCM/gold in addition to standardized seeds."""
from scripts.round12_common import *
from scripts.round12_measure import run,timing_metrics

def main():
    jobs=[(7007,44100,ROOT/'var/qa/round07/live/synthetic','input.json')]
    jobs += [(seed,sr,ROOT/f'var/qa/round08/live/synthetic/{seed}/{sr}','hmm-input.json') for seed in SEEDS_AB for sr in (44100,48000)]
    rows=[]
    for seed,sr,source,name in jobs:
        dest=OUT/f'legacy/{seed}/{sr}';dest.mkdir(parents=True,exist_ok=True)
        gold=read(source/'gold.json');manifest=read(source/name);manifest['output']=str(dest/'output.json')
        result=run(manifest,dest)
        case=dict(clocks=gold['bar_clocks'],bpm=manifest['bpm'],sounds=[(n['time'],'',1) for n in gold['notes'] if n['time'] is not None]+[(9.13,'snare',1),(31.17,'kick',1)])
        row=dict(seed=seed,sample_rate=sr,original_pcm=True,T1=timing_metrics(case,result));rows.append(row)
        write(dest/'metrics.json',row);write(OUT/'synthetic-legacy.json',rows);print(seed,sr,row,flush=True)
if __name__=='__main__':main()
