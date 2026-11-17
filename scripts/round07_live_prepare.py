"""Signal-only PCM export and fixed truth construction; no reference writes."""
from pathlib import Path
import json,subprocess,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.scores.importer import events as score_events
from scripts.round07_pdf_eval import SOURCE,OUT as PDF_OUT,DEVELOPMENT,write,digest
from backend.app.practice.compare import compare
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from fractions import Fraction

OUT=runtime.VAR/'qa/round07/live'


def read(path):return json.loads(path.read_text(encoding='utf-8'))


def stem(song,level):
    base=SOURCE/song
    if song in ('shutdown','cheongrok'):
        result=read(base/f'lv{level}/round04-final/result.json')
        return base/'round04-api/jobs'/result['state']['id']/'separated/drums.wav'
    return base/f'lv{level}/round05/separated/drums.wav'


def raw_events(song,level):return read(SOURCE/song/f'lv{level}/round05/stem-original.json')['variants']['original-w1h1']


def union_times(reference):
    values=sorted({reference['first_downbeat_seconds']+((b['number']-1)*16+h['tick'])*15/reference['bpm'] for b in reference['bars'] for h in b['hits'] if h.get('tick') is not None and not h.get('exclude_from_grid') and not h.get('uncertain')})
    groups=[]
    for value in values:
        if groups and value-groups[-1][0]<=.030:groups[-1].append(value)
        else:groups.append([value])
    return [sum(g)/len(g) for g in groups]


def match_times(truth,detected,tolerance=.05):
    # Global nearest edges, deterministic one-to-one, ±50ms exactly.
    import bisect
    edges=[]
    for j,time in enumerate(detected):
        for i in range(bisect.bisect_left(truth,time-tolerance),bisect.bisect_right(truth,time+tolerance)):
            edges.append((abs(time-truth[i]),i,j))
    used_t=set();used_p=set()
    for distance,i,j in sorted(edges):
        if i not in used_t and j not in used_p:used_t.add(i);used_p.add(j)
    tp=len(used_t);fp=len(detected)-tp;fn=len(truth)-tp
    return dict(tp=tp,fp=fp,fn=fn,recall=tp/(tp+fn) if tp+fn else None,precision=tp/(tp+fp) if tp+fp else None)


def real(song,level,mix=False,current_precise=False):
    dest=OUT/song/f'lv{level}';dest.mkdir(parents=True,exist_ok=True)
    reference_path=SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json';reference=read(reference_path)
    source=SOURCE/song/f'lv{level}.wav' if mix else stem(song,level)
    data,sr=sf.read(source,dtype='float32',always_2d=True);mono=data.mean(axis=1);ratio=Fraction(22050,sr)
    pcm=resample_poly(mono,ratio.numerator,ratio.denominator).astype('<f4');kind='mix' if mix else 'stem';pcm_path=dest/f'{kind}.f32';pcm.tofile(pcm_path)
    score=read(PDF_OUT/song/f'lv{level}/import.json');events=score_events(score)
    manifest=dict(pcm=str(pcm_path),sampleRate=22050,events=events,bpm=score['bpm'],startTime=reference['first_downbeat_seconds'],output=str(dest/f'{kind}-output.json'))
    write(dest/f'{kind}-input.json',manifest)
    subprocess.run(['node','scripts/round07_live_eval.mjs',str(dest/f'{kind}-input.json')],check=True)
    result=read(dest/f'{kind}-output.json')
    selected=set(reference['selected_measures']);first=reference['first_downbeat_seconds'];sixteenth=15/reference['bpm']
    predicted=[e['time'] for e in result['onsets'] if int((e['time']-first)/sixteenth//16)+1 in selected and e['time']>=first-.05]
    detection=match_times(union_times(reference),predicted)
    precise=None;agreement=None
    if not mix:
        if current_precise:
            bank=read(dest/'current-precise-raw.json');assert bank['identity']['audio_sha256']==digest(source)
            variant='current default original, same audio signature';performance=bank['raw']['events']
        else:
            # Development exploration only; final runner requires exact current
            # same-audio signature, not the older partial decode banks.
            bank=read(SOURCE/song/f'lv{level}/round05/stem-original.json')
            assert bank['signature']['audio_sha256']==digest(source),'Precise cache does not correspond to this same audio'
            variant='original-w1h1' if 'original-w1h1' in bank['variants'] else 'original-w0h1';performance=bank['variants'][variant]
        precise=compare(events,score['bpm'],performance)
        write(dest/'precise.json',precise)
        live={(n['grid_tick'],n['instrument']):n for n in result['notes']}
        pairs=[(live[(n['grid_tick'],n['instrument'])],n) for n in precise['notes'] if n['status']!='missed' and (n['grid_tick'],n['instrument']) in live and live[(n['grid_tick'],n['instrument'])]['status']!='missed']
        matches=sum(a['status']==b['status'] for a,b in pairs);agreement=dict(matched_both=len(pairs),agree=matches,ratio=matches/len(pairs) if pairs else None)
    row=dict(song=song,level=level,input=kind,source_sha256=digest(source),reference_sha256=digest(SOURCE/song/f'lv{level}.reference.json'),clock_sha256=digest(reference_path),
             seconds=result['seconds'],audio_seconds=result['duration'],L2=detection,L4=agreement,
             start='ROUND-06 fixed acoustic clock; count-in anchor, no fit to detector output',sample_rate=22050,
             L2_pass=detection['recall']>=.90 and detection['precision']>=.85,L4_pass=agreement['ratio']>=.85 if agreement and agreement['ratio'] is not None else None)
    if not mix:row['precise_cached_variant']=variant
    write(dest/f'{kind}-metrics.json',row);print(json.dumps(row,ensure_ascii=False),flush=True);return row


def synthetic():
    dest=OUT/'synthetic';dest.mkdir(parents=True,exist_ok=True)
    sr=44100;bpm=100;cursor=2.;rng=np.random.default_rng(7007);events=[];gold=[];sounds=[];bar_clocks=[]
    jitter=[0,.020,-.020,.050,-.050,.100,-.100,.150,-.150,0,0,0,0,0,0,0]
    for bar in range(24):
        ratio=[1,1.03,1.08,.97,.92,1][(bar//4)%6];sixteenth=15/bpm/ratio;bar_clocks.append(dict(bar=bar+1,start=cursor,bpm=bpm*ratio))
        if bar not in (10,11):
            for tick in range(0,16,2):
                instrument='kick' if tick%8==0 else 'snare' if tick%8==4 else 'closed_hat';index=len(events)
                events.append(dict(grid_tick=bar*16+tick,instrument=instrument))
                deviation=jitter[(bar*8+tick//2)%len(jitter)]
                omitted=(bar,tick) in {(3,4),(7,8),(15,12),(22,2)}
                time=cursor+tick*sixteenth+deviation
                status='missed' if omitted else 'ok' if abs(deviation*1000)<=min(40,.18*sixteenth*1000) else 'early' if deviation<0 else 'late'
                gold.append(dict(index=index,status=status,time=None if omitted else time,expected=cursor+tick*sixteenth))
                if not omitted:sounds.append((time,instrument))
        cursor+=16*sixteenth
    clicks=list(np.arange(2,cursor,.6));total=int((cursor+1)*sr);pcm=np.zeros(total,dtype=np.float32)
    for time,instrument in sounds+[(9.13,'snare'),(31.17,'kick')]:
        length=int(.12*sr);t=np.arange(length)/sr
        if instrument=='kick':sound=.8*np.sin(2*np.pi*(70*t+50*t*np.exp(-t*40)))*np.exp(-t*50)
        elif instrument=='snare':sound=(rng.normal(0,.25,length)+.4*np.sin(2*np.pi*190*t))*np.exp(-t*60)
        else:
            noise=rng.normal(0,.18,length);sound=np.concatenate(([0],np.diff(noise)))*np.exp(-t*90)
        start=int(time*sr);pcm[start:start+length]+=sound[:min(length,total-start)]
    for time in clicks:
        length=int(.012*sr);t=np.arange(length)/sr;start=int(time*sr);pcm[start:start+length]+=.035*np.sin(2*np.pi*2400*t)*np.exp(-t*350)
    pcm_path=dest/'self-made.f32';pcm.astype('<f4').tofile(pcm_path);sf.write(dest/'self-made.wav',pcm,sr,subtype='PCM_16')
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,events=events,bpm=bpm,startTime=2.,clicks=clicks,output=str(dest/'output.json'))
    write(dest/'input.json',manifest);write(dest/'gold.json',dict(notes=gold,bar_clocks=bar_clocks,unscored_extras=2,restart_bar=13))
    subprocess.run(['node','scripts/round07_live_eval.mjs',str(dest/'input.json')],check=True)
    result=read(dest/'output.json');actual={n['index']:n for n in result['notes']}
    agree=sum(actual.get(n['index'],{}).get('status')==n['status'] for n in gold)
    bpm_checks=[]
    for i,bar in enumerate(bar_clocks):
        if i<2:continue
        # Check at the end of every two-bar window, including tempo changes.
        time=bar['start']-.05;state=min(result['trace'],key=lambda s:abs(s['time']-time));expected=bar_clocks[i-1]['bpm']
        bpm_checks.append(dict(measure=i,expected=expected,displayed=state['bpm'],error=abs(state['bpm']-expected)))
    resume=bar_clocks[12]['start'];resumed=[actual[n['index']]['played_time'] for n in gold if n['time'] is not None and n['time']>=resume and n['index'] in actual and actual[n['index']]['played_time'] is not None and abs(actual[n['index']]['played_time']-n['time'])<=.05]
    restart_delay=(min(resumed)-resume)/(240/bar_clocks[12]['bpm']) if resumed else None
    row=dict(notes=len(gold),agree=agree,accuracy=agree/len(gold),L3_pass=agree/len(gold)>=.95,
             seconds=result['seconds'],restart='two written rest bars then resume; explicit unplanned skip stress is a separate test',final_bpm=result['bpm'],expected_final_bpm=100,
             clicks=len(clicks),onsets=len(result['onsets']),restart_delay_bars=restart_delay,bpm_after_two_bars=bpm_checks,bpm_max_error=max(b['error'] for b in bpm_checks))
    row['L3_pass']=row['L3_pass'] and restart_delay is not None and restart_delay<=2 and row['bpm_max_error']<=2
    # Skip two written bars, preserving every other gold onset and label.
    left=bar_clocks[16]['start'];right=bar_clocks[18]['start'];skipped=np.concatenate((pcm[:int(left*sr)],pcm[int(right*sr):]));skipped_path=dest/'skip-two-bars.f32';skipped.tofile(skipped_path)
    skip_input={**manifest,'pcm':str(skipped_path),'output':str(dest/'skip-output.json'),'clicks':[t if t<left else t-(right-left) for t in clicks if t<left or t>=right]}
    write(dest/'skip-input.json',skip_input);subprocess.run(['node','scripts/round07_live_eval.mjs',str(dest/'skip-input.json')],check=True)
    skipped_result=read(dest/'skip-output.json');by_index={n['index']:n for n in skipped_result['notes']};candidates=[]
    for note in gold:
        if note['time'] is None or note['time']<right:continue
        actual_note=by_index.get(note['index'],{})
        if actual_note.get('played_time') is not None and abs(actual_note['played_time']-(note['time']-(right-left)))<=.05:candidates.append(actual_note['played_time'])
    skip_delay=(min(candidates)-left)/(240/bar_clocks[18]['bpm']) if candidates else None
    row['skip_resync_delay_bars']=skip_delay;row['skip_resyncs']=skipped_result['resyncs'];row['L3_pass']=row['L3_pass'] and skip_delay is not None and skip_delay<=2
    write(dest/'metrics.json',row);print(json.dumps(row,ensure_ascii=False));return row


if __name__=='__main__':
    if '--synthetic' in sys.argv:synthetic()
    elif '--development' in sys.argv:write(OUT/'development.json',[real(*pair) for pair in DEVELOPMENT])
    else:raise SystemExit('Use --synthetic or --development; confirmation only from E frozen runner')
