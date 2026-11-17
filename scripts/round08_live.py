"""Same-rate tuning comparison; references remain read-only."""
import argparse
import os
import subprocess
from fractions import Fraction
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from scripts.round08_common import *
from scripts.round07_live_prepare import stem, match_times
from scripts.round08_reference import union_times,selected_time
from backend.app.scores.importer import events as score_events
from backend.app.practice.compare import compare

def run(manifest,path):
    write(path,manifest)
    subprocess.run(['node','scripts/round08_live_eval.mjs',str(path)],check=True,capture_output=True)
    return read(manifest['output'])

def coalesce(values):
    groups=[]
    for t in sorted(values):
        if groups and t-groups[-1][0]<=.030:groups[-1].append(t)
        else:groups.append([t])
    return [sum(g)/len(g) for g in groups]

def real(song,level,sr=44100,method='hmm',detector='bands'):
    confirmation_guard(song=song)
    dest=OUT/'live'/song/f'lv{level}';dest.mkdir(parents=True,exist_ok=True)
    score=read(OUT/'pdf'/song/f'lv{level}'/'import.json');events=score_events(score)
    heldout=read(OUT/'confirmation-inputs'/song/f'lv{level}/meta.json') if song in ('hama','oort') else None
    source=Path(heldout['stem']) if heldout else stem(song,level)
    reference_path=Path(heldout['reference_overlay']) if heldout else SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json'
    ref=read(reference_path)
    pcm_path=dest/f'stem-{sr}.f32'
    if not pcm_path.exists():
        data,rate=sf.read(source,dtype='float32',always_2d=True);ratio=Fraction(sr,rate)
        resample_poly(data.mean(axis=1),ratio.numerator,ratio.denominator).astype('<f4').tofile(pcm_path)
    label=f'{sr}-{method}-{detector}'
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,events=events,bpm=score['bpm'],startTime=ref['first_downbeat_seconds'],
                  output=str(dest/f'{label}-output.json'),method=method,detector=detector)
    result=run(manifest,dest/f'{label}-input.json')
    selected=set(ref['selected_measures']);first=ref['first_downbeat_seconds'];sixteenth=15/ref['bpm']
    predicted=coalesce(e['time'] for e in result['onsets'] if selected_time(ref,e['time']))
    detection=match_times(union_times(ref),predicted)
    precise_path=dest/'precise.json'
    if precise_path.exists():precise=read(precise_path)
    else:
        cached=Path(heldout['precise_cache']) if heldout else runtime.VAR/'qa/round07/live'/song/f'lv{level}/current-precise-raw.json'
        bank=read(cached);assert bank['identity']['audio_sha256']==digest(source)
        precise=compare(events,score['bpm'],bank['raw']['events']);write(precise_path,precise)
    live={(n['grid_tick'],n['instrument']):n for n in result['notes']}
    pairs=[(live[(n['grid_tick'],n['instrument'])],n) for n in precise['notes'] if n['status']!='missed' and (n['grid_tick'],n['instrument']) in live and live[(n['grid_tick'],n['instrument'])]['status']!='missed']
    agree=sum(a['status']==b['status'] for a,b in pairs);reasons={}
    for a,b in pairs:
        if a['status']==b['status']:continue
        if abs(a['played_time']-b['time'])>.050:reason='different_onset_or_alignment'
        elif abs((a.get('offset_ms') or 0)-(b.get('offset_ms') or 0))>10:reason='causal_vs_offline_local_clock'
        else:reason='tolerance_boundary'
        reasons[reason]=reasons.get(reason,0)+1
    agreement=dict(matched_both=len(pairs),agree=agree,ratio=agree/len(pairs) if pairs else 0,causes=reasons)
    row=dict(song=song,level=level,sample_rate=sr,method=method,detector=detector,engine_sha256=digest(ROOT/'frontend/live-engine.mjs'),source_sha256=digest(source),clock_sha256=digest(reference_path),
             L2=detection,L4=agreement,L2_pass=detection['recall']>=.90 and detection['precision']>=.85,
             L4_pass=agreement['ratio']>=.85,seconds=result['seconds'],resyncs=len(result['resyncs']))
    write(dest/f'{label}-metrics.json',row);print(song,level,sr,method,detector,'L2',detection['recall'],detection['precision'],'L4',agreement['ratio'],flush=True)
    return row

def synthetic(seed,sr=44100,method='hmm'):
    """Self-authored stress: tempo, ±20..150ms, misses/extras, rest and skip.

    The same generation and scoring rules apply to A and B. B is created only
    inside the one-shot runner after its commit and PREP barriers.
    """
    confirmation_guard(seed=seed)
    dest=OUT/'live/synthetic'/str(seed)/str(sr);dest.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(seed);bpm=130;cursor=2.;events=[];gold=[];sounds=[];clocks=[]
    deviations=[0,.020,-.020,.050,-.050,.100,-.100,.150,-.150,0,0,0,0,0,0,0]
    for bar in range(32):
        rate=[1,1.03,1.08,.97,.92,1,1.08,1][bar//4];tick_seconds=15/bpm/rate
        clocks.append(dict(bar=bar+1,start=cursor,bpm=bpm*rate))
        if bar not in (10,11):
            ticks=sorted(set(range(0,16,2))|({int(rng.integers(0,16))} if bar%4==3 else set()))
            for tick in ticks:
                instrument='kick' if tick%8==0 else 'snare' if tick%8==4 or tick%2 else 'closed_hat'
                index=len(events);events.append(dict(grid_tick=bar*16+tick,instrument=instrument))
                error=deviations[(bar*8+tick//2)%len(deviations)]
                omitted=(bar,tick) in {(3,4),(7,8),(15,12),(22,2)}
                time=cursor+tick*tick_seconds+error
                status='missed' if omitted else 'ok' if abs(error*1000)<=min(40,.18*tick_seconds*1000) else 'early' if error<0 else 'late'
                gold.append(dict(index=index,status=status,time=None if omitted else time,expected=cursor+tick*tick_seconds))
                if not omitted:sounds.append((time,instrument,float(rng.uniform(.35,1))))
        cursor+=16*tick_seconds
    pcm=np.zeros(int((cursor+1)*sr),dtype=np.float32)
    for time,instrument,gain in sounds+[(9.13,'snare',1),(31.17,'kick',1)]:
        t=np.arange(int(.12*sr))/sr
        if instrument=='kick':sound=.8*np.sin(2*np.pi*70*t)*np.exp(-t*50)
        elif instrument=='snare':sound=(rng.normal(0,.25,len(t))+.4*np.sin(2*np.pi*190*t))*np.exp(-t*60)
        else:
            noise=rng.normal(0,.18,len(t));sound=np.concatenate(([0],np.diff(noise)))*np.exp(-t*90)
        start=int(time*sr);pcm[start:start+len(t)]+=gain*sound
    clicks=list(np.arange(2,cursor,60/bpm))
    for time in clicks:
        t=np.arange(int(.012*sr))/sr;start=int(time*sr);pcm[start:start+len(t)]+=.035*np.sin(2*np.pi*2400*t)*np.exp(-t*350)
    pcm_path=dest/'self-made.f32';pcm.astype('<f4').tofile(pcm_path)
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,events=events,bpm=bpm,startTime=2.,clicks=clicks,method=method,
                  detector='single' if method=='local' else 'bands',output=str(dest/f'{method}-output.json'))
    write(dest/'gold.json',dict(notes=gold,bar_clocks=clocks))
    result=run(manifest,dest/f'{method}-input.json');actual={n['index']:n for n in result['notes']}
    agree=sum(actual.get(n['index'],{}).get('status')==n['status'] for n in gold)
    checks=[]
    for i,bar in enumerate(clocks):
        if i<2:continue
        state=min(result['trace'],key=lambda s:abs(s['time']-(bar['start']-.05)))
        checks.append(dict(measure=i,expected=clocks[i-1]['bpm'],displayed=state['bpm'],error=abs(state['bpm']-clocks[i-1]['bpm'])))
    def delay(output,start,cut=0,after=None):
        by_index={n['index']:n for n in output['notes']};values=[]
        for n in gold:
            if n['time'] is None or n['time']<(after if after is not None else start):continue
            played=by_index.get(n['index'],{}).get('played_time')
            if played is not None and abs(played-(n['time']-cut))<=.05:values.append(played)
        return (min(values)-start)/(240/clocks[12 if not cut else 18]['bpm']) if values else None
    rest=delay(result,clocks[12]['start'])
    left,right=clocks[16]['start'],clocks[18]['start']
    skipped=np.concatenate((pcm[:int(left*sr)],pcm[int(right*sr):]));skip_path=dest/'skip.f32';skipped.tofile(skip_path)
    skip={**manifest,'pcm':str(skip_path),'output':str(dest/f'{method}-skip-output.json'),
          'clicks':[t if t<left else t-(right-left) for t in clicks if t<left or t>=right]}
    skip_result=run(skip,dest/f'{method}-skip-input.json');skip_delay=delay(skip_result,left,right-left,right)
    row=dict(seed=seed,sample_rate=sr,method=method,engine_sha256=digest(ROOT/'frontend/live-engine.mjs'),notes=len(gold),agree=agree,accuracy=agree/len(gold),restart_delay_bars=rest,
             skip_resync_delay_bars=skip_delay,bpm_max_error=max(c['error'] for c in checks),bpm_after_two_bars=checks)
    row['L3_pass']=row['accuracy']>=.95 and rest is not None and rest<=2 and skip_delay is not None and skip_delay<=2 and row['bpm_max_error']<=2
    write(dest/f'{method}-metrics.json',row);print('synthetic',seed,sr,method,row['accuracy'],rest,skip_delay,row['bpm_max_error'],flush=True)
    return row

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tuning',action='store_true');p.add_argument('--compare',action='store_true');p.add_argument('--synthetic',action='store_true');a=p.parse_args()
    if a.synthetic:write(OUT/'live/synthetic-A.json',[synthetic(seed,sr,method) for method in ('local','dtw','hmm') for seed in (8081,8082,8083) for sr in (44100,48000)])
    if a.compare:write(OUT/'live/method-comparison.json',[real(s,n,44100,m,d) for m,d in [('local','single'),('dtw','bands'),('hmm','bands')] for s,n in [('shutdown',1),('gaehwa',1)]])
    if a.tuning:write(OUT/'live/tuning.json',[real(s,n,sr) for s,n in TUNING for sr in (44100,48000)])
