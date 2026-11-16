"""Reference-free per-recording tom pitch candidates; never changes onsets."""
from collections import Counter
import numpy as np

TOMS=('high_tom','mid_tom','floor_tom')

def centroids(path,events):
    import soundfile as sf
    samples,sr=sf.read(path,dtype='float32',always_2d=True)
    wave=samples.mean(axis=1)
    values=[]
    for e in events:
        if e['instrument'] not in TOMS:continue
        clip=wave[max(0,int((e['onset']+.02)*sr)):int((e['onset']+.16)*sr)]
        if len(clip)<16:values.append(float('nan'));continue
        power=abs(np.fft.rfft(clip*np.hanning(len(clip))))**2
        hz=np.fft.rfftfreq(len(clip),1/sr)
        band=(hz>=60)&(hz<=1000)
        weights=power[band]
        values.append(float(np.sum(hz[band]*weights)/weights.sum()) if weights.sum()>1e-12 else float('nan'))
    return values

def reassign(events,features,method):
    result=[dict(e) for e in events]
    if method=='identity':return result
    if method not in ('spectral3','spectral_adaptive'):raise ValueError('Unknown tom method')
    indices=[i for i,e in enumerate(events) if e['instrument'] in TOMS]
    if len(indices)!=len(features):raise ValueError('Tom features do not match attacks')
    valid=[j for j,v in enumerate(features) if np.isfinite(v) and v>0]
    if len(valid)<6:return result
    x=np.log(np.array([features[j] for j in valid]))
    def cluster(k):
        centers=np.quantile(x,np.linspace(0,1,k))
        for _ in range(30):
            labels=np.argmin(abs(x[:,None]-centers),axis=1)
            updated=np.array([np.mean(x[labels==i]) if np.any(labels==i) else centers[i] for i in range(k)])
            if np.max(abs(updated-centers))<1e-8:break
            centers=updated
        return centers,labels
    k=3
    centers,labels=cluster(k)
    if method=='spectral_adaptive':
        while k>1 and (min(np.bincount(labels,minlength=k))<2 or min(np.diff(centers))<np.log(1.12)):
            k-=1;centers,labels=cluster(k)
        if k==1:return result
    names=list(TOMS)
    if k==2:
        # Do not fabricate a missing middle drum: retain the two most supported
        # original model classes, then order them by acoustic pitch.
        support=Counter(events[indices[j]]['instrument'] for j in valid)
        names=sorted(sorted(TOMS,key=lambda n:(-support[n],TOMS.index(n)))[:2],key=TOMS.index)
    for j,label in zip(valid,labels):
        item=result[indices[j]]
        item['instrument']=names[k-1-int(label)]
    return result
