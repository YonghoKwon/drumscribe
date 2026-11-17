"""Declared tuning stems and frozen offline T2, no model-based onset truth."""
from fractions import Fraction
import soundfile as sf
from scipy.signal import resample_poly
from scripts.round09_common import *
from scripts.round09_onset import offline_onsets,METHOD
from scripts.round09_measure import run,pairs,stats
from scripts.round07_live_prepare import stem
from backend.app.scores.importer import events

def tuning_input(song,level):
    if (song,level) not in TUNING:raise ValueError('Not tuning')
    if song in ('hama','oort'):
        meta=read(ROOT/f'var/qa/round08/confirmation-inputs/{song}/lv{level}/meta.json')
        source=Path(meta['stem']);ref=read(meta['reference_overlay'])
    else:
        source=stem(song,level);ref=read(SOURCE/song/f'lv{level}/round06/clock/reference-overlay.json')
    return dict(song=song,level=level,stem=str(source),offset=ref['first_downbeat_seconds'],score=str(OUT/f'pdf/{song}/lv{level}/import.json'))

def measure(item,sr):
    song,level=item['song'],item['level'];dest=OUT/'real'/song/f'lv{level}'/str(sr);dest.mkdir(parents=True,exist_ok=True)
    data,rate=sf.read(item['stem'],dtype='float32',always_2d=True);ratio=Fraction(sr,rate)
    pcm=resample_poly(data.mean(axis=1),ratio.numerator,ratio.denominator).astype('<f4')
    truth=offline_onsets(pcm,sr);write(dest/'offline.json',dict(method=METHOD,source_sha256=digest(item['stem']),times=truth))
    pcm_path=dest/'stem.f32';pcm.tofile(pcm_path)
    score=read(item['score']) if item.get('score') else None
    manifest=dict(pcm=str(pcm_path),sampleRate=sr,bpm=score['bpm'] if score else 120,startTime=item.get('offset',0),events=events(score) if score else [],output=str(dest/'output.json'))
    result=run(manifest,dest)
    groups=[]
    for e in result['onsets']:
        if groups and e['time']-groups[-1][0]<=.030:groups[-1].append(e['time'])
        else:groups.append([e['time']])
    predicted=[sum(g)/len(g) for g in groups];matched=pairs(truth,predicted)
    errors=[abs(truth[i]-predicted[j])*1000 for i,j in matched]
    row=dict(song=song,level=level,sample_rate=sr,**stats(errors),truth=len(truth),predicted=len(predicted),matched=len(matched),
        recall=len(matched)/len(truth) if truth else 0,precision=len(matched)/len(predicted) if predicted else 0,method=METHOD)
    row['pass']=row['median_ms'] is not None and row['median_ms']<=10 and row['p95_ms']<=25 and row['recall']>=.90
    write(dest/'metrics.json',row);print(song,level,sr,'T2',row,flush=True);return row

if __name__=='__main__':
    items=[tuning_input(*p) for p in TUNING];write(OUT/'tuning-inputs.json',items)
    rows=[]
    for item in items:
        for sr in (44100,48000):
            rows.append(measure(item,sr));write(OUT/'real-tuning.json',rows)
