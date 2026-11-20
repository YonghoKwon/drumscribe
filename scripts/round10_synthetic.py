"""Unchanged ROUND-09 distribution for tuning C/D; E requires frozen ledger.

All attacks, misses and insertions are scored; no quiet/tempo/rest exclusions.
The same distribution, audio and matching apply to C and D.
"""
import numpy as np
from scripts.round10_common import *

def generate(seed,sr):
    if seed in SEEDS_E:
        ledger=read(OUT/'confirmation.json')
        assert ledger['status']=='running' and ledger['frozen_commit']
    elif seed not in SEEDS_C + SEEDS_D:raise ValueError('Undeclared seed')
    return generate_performance(seed,sr)


def generate_performance(seed,sr):
    """Render one independent performance with the ROUND-10 distribution."""
    rng=np.random.default_rng(seed);bpm=130;cursor=2.;clocks=[];notes=[];sounds=[];score=[];previous_expected=None
    # 32 bars, 2-bar silence, tempo ±3..8%, omissions and isolated extras.
    for bar in range(32):
        rate=[1,1.03,1.08,.97,.92,1,1.08,1][bar//4];beat=60/bpm/rate
        clocks.append(dict(bar=bar+1,start=cursor,bpm=bpm*rate))
        ticks=list(range(0,16,2))
        if bar%4==3:ticks=sorted(set(ticks+[int(rng.integers(1,16))]))
        if bar not in (10,11):
            for j,tick in enumerate(ticks):
                inst='kick' if tick%8==0 else 'snare' if tick%8==4 or tick%2 else 'closed_hat'
                expected=cursor+tick*beat/4
                left=(tick-ticks[j-1]) if j else ((expected-previous_expected)*4/beat if previous_expected is not None else 2)
                right=(ticks[j+1]-tick) if j+1<len(ticks) else 16-tick
                limit=min(left,right)*beat/4*.35
                # Strictly less than 35%; 80% within ±30ms. No ambiguous
                # matching, and no reduction of judge tolerance or gates.
                magnitude=float(rng.uniform(0,min(.030,limit*.999))) if rng.random()<.8 else float(rng.uniform(min(.040,limit*.8),limit*.999))
                error=magnitude*int(rng.choice([-1,1]));previous_expected=expected
                omitted=(bar,tick) in {(3,4),(7,8),(15,12),(22,2)}
                index=len(score);score.append(dict(grid_tick=bar*16+tick,instrument=inst))
                ms=error*1000;tol=min(40,.18*beat/4*1000)
                notes.append(dict(index=index,tick=bar*16+tick,expected=expected,time=None if omitted else expected+error,error_ms=ms,
                                  status='missed' if omitted else 'ok' if abs(ms)<=tol else 'early' if ms<0 else 'late',limit_ms=limit*1000))
                if not omitted:sounds.append((expected+error,inst,float(rng.uniform(.35,1))))
            # A free slot midway between grid eighths, outside both 35%
            # neighborhoods. Insertions remain part of the detector input.
            if bar in (6,20):sounds.append((cursor+beat*.25,'snare',.7))
        cursor+=4*beat
    pcm=np.zeros(int((cursor+1)*sr),dtype=np.float32)
    for time,inst,gain in sounds:
        t=np.arange(int(.12*sr))/sr
        if inst=='kick':sound=.8*np.sin(2*np.pi*70*t)*np.exp(-t*50)
        elif inst=='snare':sound=(rng.normal(0,.25,len(t))+.4*np.sin(2*np.pi*190*t))*np.exp(-t*60)
        else:sound=np.r_[0,np.diff(rng.normal(0,.18,len(t)))]*np.exp(-t*90)
        start=round(time*sr);pcm[start:start+len(t)]+=gain*sound
    clicks=[]
    for bar in range(32):
        if bar%4>=2:continue # 2 audible / 2 silent
        for beat in range(4):clicks.append(clocks[bar]['start']+beat*60/bpm)
    for time in clicks:
        t=np.arange(int(.012*sr))/sr;start=round(time*sr)
        pcm[start:start+len(t)]+=.035*np.sin(2*np.pi*2400*t)*np.exp(-t*350)
    for i,note in enumerate(notes):
        gaps=[]
        if i:gaps.append(note['expected']-notes[i-1]['expected'])
        if i+1<len(notes):gaps.append(notes[i+1]['expected']-note['expected'])
        assert abs(note['error_ms'])<min(gaps)*.35*1000,'Ambiguous cross-bar synthetic ground truth'
    return dict(pcm=pcm,events=score,gold=notes,clocks=clocks,clicks=clicks,bpm=bpm,sounds=sounds)
