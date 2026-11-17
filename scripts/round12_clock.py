from scripts.round12_common import *
from scripts.round12_measure import timing_metrics
import subprocess

def main():
    items=[]
    for seed in SEEDS_C+SEEDS_D+SEEDS_E:
        for sr in (44100,48000):
            source=ROOT/f'var/qa/round10/synthetic/{seed}/{sr}/output.json'
            dest=OUT/f'clock/{seed}/{sr}';dest.mkdir(parents=True,exist_ok=True)
            items.append(dict(seed=seed,sr=sr,source=str(source),output=str(dest/'output.json')))
    write(OUT/'clock-input.json',items)
    subprocess.run(['node','scripts/round12_clock_eval.mjs',str(OUT/'clock-input.json')],check=True,capture_output=True)
    rows=[];baseline=[]
    for i in items:
        gold=read(ROOT/f'var/qa/round10/synthetic/{i["seed"]}/{i["sr"]}/gold.json')
        result=read(i['output']);before=read(i['source']);before['ideal']=result['ideal'];before['estimated_phase']=result['estimated_phase']
        rows.append(dict(seed=i['seed'],sample_rate=i['sr'],T1=timing_metrics(gold,result)))
        baseline.append(dict(seed=i['seed'],sample_rate=i['sr'],T1=timing_metrics(gold,before)))
    write(OUT/'clock-tuning.json',rows);write(OUT/'baseline-fixed.json',baseline)
    for r in rows:print(r['seed'],r['sample_rate'],[(k,round(v['median_ms'],3),round(v['p95_ms'],3),round(v['agreement'],3),round(v['steady_bpm_max_error'],3)) for k,v in r['T1'].items()],flush=True)
if __name__=='__main__':main()
