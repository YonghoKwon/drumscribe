"""T2 tuning, unchanged score pairing and acoustic timing plus missed-note strata."""
import subprocess
import numpy as np
from pathlib import Path
from scripts.round12_common import *
from scripts.round12_signal import sound_starts,summarize
from scripts.round12_measure import pairs
from scripts.round10_real import coalesce
from scripts.round08_reference import union_times,timeline,variable_tempo

def tuning_input(song,level):
    from scripts.round10_real import tuning_input as previous
    item=previous(song,level)
    # previous() writes only a ROUND-10 overlay in this same worktree. Avoid it
    # here: use its already saved immutable ROUND-10 inputs instead.
    return item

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
    starts,unresolved=sound_starts(pcm,sr,truth);write(dest/'sound-starts.json',dict(times=starts,unresolved=unresolved,method='ROUND-12-method.md C'))
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,parameters=parameters or {},output=str(dest/f'{label}-output.json'))
    write(dest/f'{label}-input.json',manifest)
    subprocess.run(['node','scripts/round12_detector.mjs',str(dest/f'{label}-input.json')],check=True,capture_output=True)
    output=read(manifest['output']);predicted=coalesce(e['time'] for e in output['onsets'])
    row=dict(song=song,level=level,sample_rate=sr,**summarize(truth,starts,predicted),unresolved=unresolved)
    old=read(ROOT/f'var/real/round10/real/{song}/lv{level}/{sr}/output.json') if song!='letter' else None
    if old:row['before']=summarize(truth,starts,coalesce(e['time'] for e in old['onsets']))
    matched=pairs(truth,predicted);used={i for i,j in matched};strata=[]
    for i,t in enumerate(truth):
        gaps=[abs(t-truth[k]) for k in (i-1,i+1) if 0<=k<len(truth)]
        gap=min(gaps) if gaps else 99
        lo=max(0,int((starts[i]-.005)*sr));hi=min(len(pcm),int((starts[i]+.020)*sr))
        strength=float(np.sqrt(np.mean(pcm[lo:hi].astype('float64')**2))) if hi>lo else 0
        families=set()
        for b in timeline(ref) if variable_tempo(ref) else []:pass
        # Reference note families within the unchanged simultaneous window.
        from scripts.round08_reference import timeline as ref_timeline
        for b in ref_timeline(ref):
            for h in b['bar']['hits']:
                if h.get('tick') is None or h.get('exclude_from_grid') or h.get('uncertain'):continue
                ht=b['start']+h['tick']*15/b['bpm']
                if abs(ht-t)<=.030:
                    name=h['instrument'];families.add('kick' if name in ('kick','pedal_hat') else 'cymbal' if any(x in name for x in ('hat','ride','crash','china','splash')) else 'snare')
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
        progress('C ?? ??',f'{song} Lv{level} 44.1/48kHz ?? ?????? ?? ??. ??? ???.')
if __name__=='__main__':main()

