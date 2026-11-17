"""T2 tuning, unchanged score pairing and acoustic timing plus missed-note strata."""
import subprocess
import numpy as np
from pathlib import Path
from scripts.round12_common import *
from scripts.round12_signal import sound_starts,summarize
from scripts.round12_measure import pairs
from scripts.round10_real import coalesce
from scripts.round08_reference import union_times,timeline,variable_tempo

def cached_input(song,level):
    reference=ROOT/f'var/real/round10/inputs/{song}/lv{level}/reference-overlay.json'
    return dict(song=song,level=level,reference=str(reference),pcm=str(ROOT/f'var/real/round10/real/{song}/lv{level}/44100/stem.f32'))

def measure(item,sr,parameters=None,label='current'):
    song,level=item['song'],item['level'];dest=MEDIA/'real'/song/f'lv{level}'/str(sr);dest.mkdir(parents=True,exist_ok=True)
    pcm_path=Path(item['pcm']) if item.get('pcm') and sr==44100 else ROOT/f'var/real/round10/real/{song}/lv{level}/{sr}/stem.f32'
    if not pcm_path.exists():
        import soundfile as sf
        from scipy.signal import resample_poly
        from fractions import Fraction
        data,rate=sf.read(item['stem'],dtype='float32',always_2d=True);ratio=Fraction(sr,rate)
        pcm=resample_poly(data.mean(axis=1),ratio.numerator,ratio.denominator).astype('<f4');pcm_path=dest/'stem.f32';pcm.tofile(pcm_path)
    pcm=np.fromfile(pcm_path,dtype='<f4');ref=read(item['reference']);truth=union_times(ref)
    cache=dest/'sound-starts.json'
    if cache.exists():
        acoustic=read(cache);starts,unresolved=acoustic['times'],acoustic['unresolved']
    else:
        starts,unresolved=sound_starts(pcm,sr,truth);write(cache,dict(times=starts,unresolved=unresolved,method='ROUND-12-method.md C'))
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,parameters=parameters or {},output=str(dest/f'{label}-output.json'))
    write(dest/f'{label}-input.json',manifest)
    subprocess.run(['node','scripts/round12_detector.mjs',str(dest/f'{label}-input.json')],check=True,capture_output=True)
    output=read(manifest['output']);predicted=coalesce(e['time'] for e in output['onsets'])
    row=dict(song=song,level=level,sample_rate=sr,**summarize(truth,starts,predicted),unresolved=unresolved)
    old=read(ROOT/f'var/real/round10/real/{song}/lv{level}/{sr}/output.json') if song!='letter' else None
    if old:row['before']=summarize(truth,starts,coalesce(e['time'] for e in old['onsets']))
    matched=pairs(truth,predicted);used={i for i,j in matched};strata=[];note_times=[]
    for b in ref['bars']:
        if variable_tempo(ref):
            line=next(r for r in timeline(ref) if r['number']==b['number']);start,rate=line['start'],line['bpm']
        else:start,rate=ref['first_downbeat_seconds']+(b['number']-1)*240/ref['bpm'],ref['bpm']
        for h in b['hits']:
            if h.get('tick') is None or h.get('exclude_from_grid') or h.get('uncertain'):continue
            name=h['instrument'];family='kick' if name in ('kick','pedal_hat') else 'cymbal' if any(x in name for x in ('hat','ride','crash','china','splash')) else 'snare'
            note_times.append((start+h['tick']*15/rate,family))
    for i,t in enumerate(truth):
        gaps=[abs(t-truth[k]) for k in (i-1,i+1) if 0<=k<len(truth)]
        gap=min(gaps) if gaps else 99
        lo=max(0,int((starts[i]-.005)*sr));hi=min(len(pcm),int((starts[i]+.020)*sr))
        strength=float(np.sqrt(np.mean(pcm[lo:hi].astype('float64')**2))) if hi>lo else 0
        families={f for nt,f in note_times if abs(nt-t)<=.030}
        strata.append(dict(time=t,families=sorted(families),rms=strength,gap_ms=gap*1000,matched=i in used,signed_sound_grid_ms=(starts[i]-t)*1000))
    write(dest/f'{label}-strata.json',strata);write(dest/f'{label}-metrics.json',row)
    print(song,level,sr,label,row,flush=True);return row

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--label',default='current');p.add_argument('--parameters',default='{}');args=p.parse_args()
    import json
    rows=[]
    for song,level in TUNING:
        for sr in (44100,48000):
            rows.append(measure(cached_input(song,level),sr,json.loads(args.parameters),args.label));write(OUT/f'real-{args.label}.json',rows)
        progress('C 영상 측정',f'{song} Lv{level} 44.1/48kHz 소리 시작·미검출 층화 완료. 확인용 미사용.')
if __name__=='__main__':main()

