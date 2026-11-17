"""Detector-independent acoustic leading edges, frozen before video measurement."""
import numpy as np
from scipy.ndimage import uniform_filter1d
from scripts.round12_common import *
from scripts.round12_measure import pairs,stats

def sound_starts(pcm,sr,truth):
    # Millisecond cells prevent a high-frequency carrier from picking its phase.
    hop=max(1,round(sr*.001));n=len(pcm)//hop
    rms=np.sqrt(np.mean(pcm[:n*hop].reshape(n,hop).astype('float64')**2,axis=1))
    smooth=uniform_filter1d(rms,2,origin=0,mode='nearest')
    baseline=np.array([np.median(smooth[max(0,i-8):i]) if i else 0 for i in range(n)])
    rise=np.maximum(0,smooth-baseline);result=[];unresolved=0
    for t in truth:
        lo=max(0,int(np.ceil((t-.050)*sr/hop)));hi=min(n-1,int(np.floor((t+.050)*sr/hop)))
        if hi<lo or np.max(rise[lo:hi+1])<=1e-7:result.append(t);unresolved+=1;continue
        peak=lo+int(np.argmax(rise[lo:hi+1]));left=max(lo,peak-12)
        floor=float(np.min(smooth[left:peak+1]));threshold=floor+(smooth[peak]-floor)*.1
        crossing=next((i for i in range(left,peak+1) if smooth[i]>=threshold),peak)
        # Refine the chosen millisecond to its first sample above local RMS.
        a=max(int((t-.050)*sr),crossing*hop);b=min(len(pcm),a+hop)
        indices=np.flatnonzero(np.abs(pcm[a:b])>=threshold)
        result.append((a+(int(indices[0]) if len(indices) else 0))/sr)
    return result,unresolved

def summarize(truth,starts,predicted):
    matched=pairs(truth,predicted)
    errors=[abs(starts[i]-predicted[j])*1000 for i,j in matched]
    grid=[abs(truth[i]-predicted[j])*1000 for i,j in matched]
    row=dict(**stats(errors),grid=stats(grid),truth=len(truth),predicted=len(predicted),matched=len(matched),recall=len(matched)/len(truth) if truth else 0)
    row['pass']=bool(errors) and row['median_ms']<=10 and row['p95_ms']<=25 and row['recall']>=.9
    return row
