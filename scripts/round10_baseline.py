"""Read ROUND-09 outputs; compare under the precommitted A T2 truth only."""
from scripts.round10_common import *
from scripts.round10_real import tuning_input,coalesce,summarize
from scripts.round08_reference import union_times

def main():
    rows=[]
    for song,level in TUNING:
        item=tuning_input(song,level);truth=union_times(read(item['reference']))
        for sr in (44100,48000):
            old=read(ROOT/f'var/qa/round09/real/{song}/lv{level}/{sr}/output.json')
            rows.append(dict(song=song,level=level,sample_rate=sr,**summarize(truth,coalesce(e['time'] for e in old['onsets']))))
    write(OUT/'T2-baseline-score-truth.json',rows)
    synthetic=[read(ROOT/f'var/qa/round09/synthetic/{seed}/{sr}/metrics.json') for seed in SEEDS_C+SEEDS_D for sr in (44100,48000)]
    write(OUT/'synthetic-baseline-CD.json',synthetic)

if __name__=='__main__':main()
