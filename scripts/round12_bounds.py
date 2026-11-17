"""Recompute causal bounds from stored tuning onsets, never held-out media."""
from scripts.round12_common import *
from scripts.round12_measure import timing_metrics
import subprocess

def main():
    jobs=[]
    for seed in TUNING_SEEDS:
        for sr in (44100,48000):
            dest=OUT/f'synthetic/{seed}/{sr}';jobs.append(dict(**read(dest/'input.json'),gold=str(dest/'gold.json'),metrics=str(dest/'metrics.json'),kind='standard'))
    for seed,sr in [(7007,44100)]+[(a,b) for a in SEEDS_AB for b in (44100,48000)]:
        dest=OUT/f'legacy/{seed}/{sr}';jobs.append(dict(**read(dest/'input.json'),seed=seed,sample_rate=sr,metrics=str(dest/'metrics.json'),kind='legacy'))
    for sr in (44100,48000):
        for delay in (25,60):
            dest=OUT/f'calibration-delayed/9091/{sr}/{delay}/room';jobs.append(dict(**read(dest/'input.json'),gold=str(dest/'gold.json'),metrics=str(dest/'metrics.json'),kind='room',delay=delay))
    write(OUT/'bounds-input.json',jobs);subprocess.run(['node','scripts/round12_bounds.mjs',str(OUT/'bounds-input.json')],check=True)
    standard=[];legacy=[];room=read(OUT/'room.json')
    for m in jobs:
        if m['kind']=='legacy':
            base=ROOT/'var/qa/round07/live/synthetic' if m['seed']==7007 else ROOT/f'var/qa/round08/live/synthetic/{m["seed"]}/{m["sample_rate"]}'
            g=read(base/'gold.json');case=dict(clocks=g['bar_clocks'],bpm=m['bpm'],sounds=[(n['time'],'',1) for n in g['notes'] if n['time'] is not None]+[(9.13,'',1),(31.17,'',1)])
        else:case=read(m['gold'])
        metrics=read(m['metrics']);metrics['T1']=timing_metrics(case,read(m['output']));write(m['metrics'],metrics)
        if m['kind']=='standard':standard.append(metrics)
        elif m['kind']=='legacy':legacy.append(metrics)
        else:
            row=next(r for r in room if r['sample_rate']==m['sampleRate'] and r['delay_ms']==m['delay']);row['T1']=metrics['T1']
    write(OUT/'synthetic-tuning.json',standard);write(OUT/'synthetic-legacy.json',legacy);write(OUT/'room.json',room)
    print('bounds updated',len(standard),len(legacy),len(room))
if __name__=='__main__':main()
