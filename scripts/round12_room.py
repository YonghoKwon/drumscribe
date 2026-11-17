"""Fixed short-room, speaker leakage and household-noise stress path."""
import numpy as np
from scipy.signal import fftconvolve,lfilter
from scripts.round12_common import *

def room(pcm,sr,seed,delay_ms):
    impulse=np.zeros(round(.15*sr),dtype='float32');impulse[0]=1
    for lag,gain in ((.018,.25),(.037,.12),(.061,.06)):impulse[round(lag*sr)]=gain
    t=np.arange(len(impulse))/sr;rng=np.random.default_rng(seed+1200)
    impulse+=rng.normal(0,.001,len(impulse)).astype('float32')*np.exp(-t/.09)
    y=fftconvolve(pcm,impulse)[:len(pcm)].astype('float32')
    # Direct arrivals, reflections and click leakage all pass through the same
    # latency path; excludeClick receives that measured device latency.
    lag=round(delay_ms/1000*sr);y=np.r_[np.zeros(lag,dtype='float32'),y]
    t=np.arange(len(y))/sr
    noise=lfilter([1],[1,-.85],rng.normal(0,.00035,len(y)))
    y+=noise.astype('float32')+.0004*np.sin(2*np.pi*60*t)+.0002*np.sin(2*np.pi*180*t)
    return y

def calibration(sr,delay):
    from scripts.round12_measure import run
    import subprocess
    times=[.5+i*.75 for i in range(8)];pcm=np.zeros(sr*7,dtype='float32')
    for time in times:
        t=np.arange(round(.012*sr))/sr;at=round(time*sr)
        pcm[at:at+len(t)]+=.035*np.sin(2*np.pi*2400*t)*np.exp(np.log(.0001/.035)*t/.012)
    pcm=room(pcm,sr,9091,delay);dest=OUT/f'room-calibration/{sr}/{delay}';dest.mkdir(parents=True,exist_ok=True)
    pcm.tofile(dest/'loopback.f32');write(dest/'input.json',dict(pcm=str(dest/'loopback.f32'),sr=sr,times=times,output=str(dest/'output.json')))
    subprocess.run(['node','scripts/round12_room_calibration.mjs',str(dest/'input.json')],check=True,capture_output=True)
    return read(dest/'output.json')

def main():
    from scripts.round12_measure import synthetic
    rows=[]
    for sr in (44100,48000):
        for delay in (25,60):
            cal=calibration(sr,delay);measured=synthetic(9091,sr,delay,cal['latencyMs'],room_condition=True)
            row=dict(sample_rate=sr,delay_ms=delay,calibration=cal,latency_error_ms=abs(cal['latencyMs']-delay),T1=measured['T1'])
            row['pass']=row['latency_error_ms']<=3 and row['T1']['target']['pass'];rows.append(row);write(OUT/'room.json',rows)
            print(row,flush=True)
if __name__=='__main__':main()
