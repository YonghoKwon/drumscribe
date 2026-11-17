"""Frozen signal-only offline truth, independent of online detector/models.

1ms hop, 2048-sample centered Hann STFT, positive log spectral difference
per fixed drum band. Full ±200ms median/MAD context, 30ms peak separation.
Each accepted peak is located at the strongest 1ms RMS rise within ±20ms.
The complete file (including silence) is processed. No score/model output is
used. Fix and commit this method before any video T2 measurements.
"""
import numpy as np
from scipy.signal import stft,find_peaks
from scipy.ndimage import median_filter,gaussian_filter1d

METHOD=dict(version=1,hop_ms=1,fft=2048,window='hann',context_ms=200,mad_ratio=2.8,peak_distance_ms=30,refine_ms=20,
            bands_hz=[[30,180],[180,2500],[2500,14000]],model=False,score=False)

def offline_onsets(pcm,sr):
    hop=round(sr*.001);_,times,z=stft(pcm,fs=sr,nperseg=2048,noverlap=2048-hop,boundary='zeros',padded=True)
    freqs=np.fft.rfftfreq(2048,1/sr);power=np.abs(z)
    novelty=[]
    for low,high in METHOD['bands_hz']:
        band=np.log1p(power[(freqs>=low)&(freqs<min(high,sr*.48))]*1000)
        flux=np.maximum(0,np.diff(band,axis=1,prepend=band[:,:1])).mean(axis=0)
        novelty.append(flux)
    context=round(.4*sr/hop)//2*2+1
    candidates=[]
    for flux in novelty:
        flux=gaussian_filter1d(flux,1)
        baseline=median_filter(flux,size=context,mode='nearest')
        mad=median_filter(np.abs(flux-baseline),size=context,mode='nearest')
        threshold=baseline+2.8*mad+max(1e-7,float(np.max(flux))*.01)
        peaks,_=find_peaks(flux,height=threshold,distance=round(.030*sr/hop))
        candidates.extend((times[i],float(flux[i]/max(threshold[i],1e-9))) for i in peaks)
    # Waveform envelope has no FFT-window centre convention. Its rising edge
    # supplies the physical time using future and past context, at 1ms hops.
    count=(len(pcm)+hop-1)//hop;padded=np.pad(pcm,(0,count*hop-len(pcm)))
    rms=np.sqrt(np.mean(padded.reshape(-1,hop)**2,axis=1));rise=np.maximum(0,np.diff(gaussian_filter1d(rms,1),prepend=0))
    refined=[]
    for time,strength in candidates:
        lo=max(0,round((time-.020)*sr/hop));hi=min(len(rise),round((time+.020)*sr/hop)+1)
        if hi>lo:refined.append(((lo+int(np.argmax(rise[lo:hi])))*hop/sr,strength))
    accepted=[]
    for time,strength in sorted(refined,key=lambda x:-x[1]):
        if all(abs(time-other)>.030 for other in accepted):accepted.append(time)
    return sorted(accepted)
