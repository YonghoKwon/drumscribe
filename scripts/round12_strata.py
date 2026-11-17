"""Read stored detection/PCM only; no new detector or reference changes."""
from scripts.round12_common import *
from scripts.round12_inputs import TUNING_ALL,tuning_input
from scripts.round12_real import cached_input
from scripts.round10_real import coalesce
from scripts.round08_reference import union_times,timeline,variable_tempo
from scripts.round12_measure import pairs
import numpy as np
import bisect

def main():
    detail=[];summary=[]
    for song,level in TUNING_ALL:
        item=tuning_input(song,level);ref=read(item['reference']);truth=union_times(ref);notes=[]
        for b in ref['bars']:
            if variable_tempo(ref):line=next(r for r in timeline(ref) if r['number']==b['number']);start,rate=line['start'],line['bpm']
            else:start,rate=ref['first_downbeat_seconds']+(b['number']-1)*240/ref['bpm'],ref['bpm']
            for h in b['hits']:
                if h.get('tick') is None or h.get('uncertain') or h.get('exclude_from_grid'):continue
                inst=h['instrument'];family='kick' if inst in ('kick','pedal_hat') else 'cymbal' if any(v in inst for v in ('hat','ride','crash','china','splash')) else 'snare'
                notes.append((start+h['tick']*15/rate,family))
        for sr in (44100,48000):
            dest=MEDIA/f'real/{song}/lv{level}/{sr}';pcm=np.fromfile(ROOT/f'var/real/round10/real/{song}/lv{level}/{sr}/stem.f32',dtype='<f4')
            output=read(dest/'current-output.json');pred=coalesce(e['time'] for e in output['onsets']);matched={i for i,j in pairs(truth,pred)}
            starts=read(dest/'sound-starts.json')['times'];strength=[]
            for t in starts:
                a=max(0,int((t-.005)*sr));b=min(len(pcm),int((t+.020)*sr));strength.append(float(np.sqrt(np.mean(pcm[a:b].astype('float64')**2))) if b>a else 0.)
            cuts=np.quantile(strength,[1/3,2/3]);rows=[]
            for i,t in enumerate(truth):
                family='+'.join(sorted({f for nt,f in notes if abs(nt-t)<=.030})) or 'unknown'
                gap=min([abs(t-truth[j]) for j in (i-1,i+1) if 0<=j<len(truth)] or [99])*1000
                rows.append(dict(family=family,strength=['weak','medium','strong'][int(np.searchsorted(cuts,strength[i],side='right'))],gap='<=120ms' if gap<=120 else '120-250ms' if gap<=250 else '>250ms',matched=i in matched))
            for dimension in ('family','strength','gap'):
                for group in sorted({r[dimension] for r in rows}):
                    selected=[r for r in rows if r[dimension]==group];found=sum(r['matched'] for r in selected)
                    summary.append(dict(song=song,level=level,sample_rate=sr,dimension=dimension,group=group,truth=len(selected),missed=len(selected)-found,recall=found/len(selected)))
    write(OUT/'missed-strata.json',summary)
    print('strata groups',len(summary))
if __name__=='__main__':main()
