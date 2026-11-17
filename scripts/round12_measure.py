"""Fixed ROUND-09 metrics; no thresholds or original match rules changed.

T1 ground truth: nearest selected 16th grid phase in the known performance
clock (local mode) or fixed target clock (target mode). This is well-defined
also for an insertion; raw authored note deviations stay in gold for L3'.
No missed or extra attacks are discarded from coverage/agreement denominators.
"""
import math,subprocess
import numpy as np
from scripts.round12_common import *
from scripts.round12_synthetic import generate

def nearest(x):return math.floor(x+.5)

def pairs(truth,predicted,tolerance=.050):
    import bisect
    edges=[]
    for j,t in enumerate(predicted):
        for i in range(bisect.bisect_left(truth,t-tolerance),bisect.bisect_right(truth,t+tolerance)):
            edges.append((abs(t-truth[i]),i,j))
    used_t=set();used_p=set();result=[]
    for d,i,j in sorted(edges):
        if i not in used_t and j not in used_p:used_t.add(i);used_p.add(j);result.append((i,j))
    return result

def stats(values):
    return dict(median_ms=float(np.median(values)) if values else None,p95_ms=float(np.percentile(values,95)) if values else None)

def run(manifest,dest):
    write(dest/'input.json',manifest)
    subprocess.run(['node','scripts/round12_eval.mjs',str(dest/'input.json')],check=True,capture_output=True)
    return read(manifest['output'])

def timing_metrics(case,result):
    truth=sorted(t for t,_,_ in case['sounds']);modes={}
    def clock_at(t):
        bar=max(0,next((i-1 for i,b in enumerate(case['clocks']) if b['start']>t),len(case['clocks'])-1));b=case['clocks'][bar]
        return bar*4+(t-b['start'])*b['bpm']/60,b['bpm']
    for mode in ('target','local','ideal','estimated_phase'):
        predicted=result[mode];matched=pairs(truth,[h['time'] for h in predicted]);errors=[];agree=0
        for i,j in matched:
            t=truth[i];phase,bpm=((t-2)*case['bpm']/60,case['bpm']) if mode=='target' else clock_at(t)
            expected=(phase-nearest(phase*4)/4)*60000/bpm
            errors.append(abs(predicted[j]['offset_ms']-expected));tol=min(40,.18*15/bpm*1000)
            status='ok' if abs(expected)<=tol else 'early' if expected<0 else 'late'
            agree+=status==predicted[j]['status']
        # Insertions, detector misses and false positives all count. Unmatched
        # events cannot silently vanish to improve classification agreement.
        denominator=len(truth)+len(predicted)-len(matched)
        row=dict(**stats(errors),agreement=agree/denominator if denominator else 0,matched=len(matched),truth=len(truth),predicted=len(predicted))
        steady=[]
        for bar in (2,3,6,7,14,15,18,19,22,23,26,27,30,31):
            if bar>=len(case['clocks']):continue
            b=case['clocks'][bar];trace=min(result['trace'],key=lambda s:abs(s['time']-b['start']))
            steady.append(abs(trace['bpm']-case['clocks'][bar-1]['bpm']))
        legacy=max(steady);steady=[]
        for s in result['trace']:
            phase,rate=clock_at(s['time']);bar=int(phase//4)
            segment=max(0,min((len(case['clocks'])-1)//4,bar//4))*4;b=case['clocks'][segment]
            if s['time']>=b['start']+8*60/b['bpm'] and s['time']<case['clocks'][-1]['start']+240/case['clocks'][-1]['bpm']:
                steady.append(abs(s.get('displayBpm',s['bpm'])-rate))
        row['legacy_boundary_bpm_error']=legacy
        row['steady_bpm_max_error']=max(steady) if steady else float('inf');row['pass']=row['median_ms'] is not None and row['median_ms']<=5 and row['p95_ms']<=15 and row['agreement']>=.97 and row['steady_bpm_max_error']<=1
        if mode in ('ideal','estimated_phase'):
            row['predictor_pass']=row['median_ms'] is not None and row['median_ms']<=5 and row['p95_ms']<=15 and row['agreement']>=.97
        modes[mode]=row
    return modes

def synthetic(seed,sr,delay_ms=0,calibration_ms=0,noise=0,room_condition=False):
    case=generate(seed,sr);dest=OUT/('calibration-delayed' if delay_ms else 'synthetic')/str(seed)/str(sr)
    if delay_ms:dest=dest/str(delay_ms)
    dest.mkdir(parents=True,exist_ok=True)
    if room_condition:
        from scripts.round12_room import room
        case['pcm']=room(case['pcm'],sr,seed,delay_ms)
        dest=dest/'room'
    elif delay_ms:
        lag=round(delay_ms/1000*sr)
        case['pcm']=np.r_[np.zeros(lag,dtype='float32'),case['pcm']]
        # The authored sound times/clocks/labels remain unchanged.
        case['pcm']+=np.random.default_rng(seed+100).normal(0,noise,len(case['pcm'])).astype('float32')
    dest.mkdir(parents=True,exist_ok=True)
    pcm_path=dest/'self-made.f32';case['pcm'].astype('<f4').tofile(pcm_path)
    write(dest/'gold.json',{k:v for k,v in case.items() if k!='pcm'})
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,bpm=case['bpm'],startTime=2.,subdivision=4,events=case['events'],clicks=case['clicks'],latencySeconds=calibration_ms/1000,output=str(dest/'output.json'))
    result=run(manifest,dest);modes=timing_metrics(case,result)
    def clock_at(t):
        bar=max(0,next((i-1 for i,b in enumerate(case['clocks']) if b['start']>t),len(case['clocks'])-1));b=case['clocks'][bar]
        return bar*4+(t-b['start'])*b['bpm']/60,b['bpm']
    position=[];sign=[]
    for i,b in enumerate(case['clocks']):
        end=case['clocks'][i+1]['start'] if i<31 else len(case['pcm'])/sr-1
        s=min(result['trace'],key=lambda s:abs(s['time']-(end-.001)))
        true_beat,true_bpm=clock_at(s['time']);position.append(abs(s['beat']-true_beat));actual_gap=true_beat-(s['time']-2)*case['bpm']/60
        sign.append(bool(np.sign(s['gapBeats'])==np.sign(actual_gap)))
    t3=dict(position_ok_ratio=sum(e<=.25 for e in position)/len(position),sign_ratio=sum(sign)/len(sign),bar_errors=position)
    t3['pass']=t3['position_ok_ratio']>=.95 and t3['sign_ratio']>=.95
    actual={n['index']:n for n in result['notes']};accuracy=sum(actual.get(n['index'],{}).get('status')==n['status'] for n in case['gold'])/len(case['gold'])
    def recovery(output,start,after,cut=0):
        by={n['index']:n for n in output['notes']};times=[]
        for n in case['gold']:
            if n['time'] is None or n['time']<after:continue
            played=by.get(n['index'],{}).get('played_time')
            if played is not None and abs(played-(n['time']-cut))<=.05:times.append(played)
        return (min(times)-start)/(240/case['clocks'][12 if not cut else 18]['bpm']) if times else None
    rest=recovery(result,case['clocks'][12]['start'],case['clocks'][12]['start'])
    left,right=case['clocks'][16]['start'],case['clocks'][18]['start'];cut=right-left
    skip=np.r_[case['pcm'][:int(left*sr)],case['pcm'][int(right*sr):]];skip_path=dest/'skip.f32';skip.tofile(skip_path)
    skip_result=run({**manifest,'pcm':str(skip_path),'clicks':[t if t<left else t-cut for t in case['clicks'] if t<left or t>=right],'output':str(dest/'skip-output.json')},dest/'skip')
    delay=recovery(skip_result,left,right,cut)
    bpm_errors=[]
    for i in range(2,32):
        b=case['clocks'][i];s=min(result['trace'],key=lambda s:abs(s['time']-(b['start']-.05)));bpm_errors.append(abs(s['follower']['bpm']-case['clocks'][i-1]['bpm']))
    l3=dict(accuracy=accuracy,rest_bars=rest,skip_bars=delay,bpm_max_error=max(bpm_errors))
    l3['pass']=accuracy>=.95 and rest is not None and rest<=2 and delay is not None and delay<=2 and max(bpm_errors)<=2
    row=dict(seed=seed,sample_rate=sr,T1=modes,T3=t3,L3=l3)
    write(dest/'metrics.json',row);print(seed,sr,'T1',modes,'T3',t3['position_ok_ratio'],t3['sign_ratio'],'L3',l3,flush=True);return row

if __name__=='__main__':
    write(OUT/'synthetic-tuning.json',[synthetic(seed,sr) for seed in TUNING_SEEDS for sr in (44100,48000)])
