"""Precommitted score-based T2 truth. Detector-independent; ±50ms 1:1 unchanged.

Tuning uses immutable authored reference notes (v2 where available), with the
ROUND-06/08 acoustic clock overlay. Simultaneous instruments within 30ms share
one truth attack. Explicit uncertainty/exclusion policy is inherited unchanged.
Signal-only ROUND-09 onset truth remains a separately reported diagnostic.
"""
from fractions import Fraction
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from scripts.round10_common import *
from scripts.round09_real import tuning_input as old_input
from scripts.round09_measure import pairs, stats
from scripts.round09_onset import offline_onsets, METHOD as SIGNAL_METHOD
from scripts.round08_reference import union_times
from backend.app.scores.importer import events

METHOD = dict(version=1, truth='authored score + frozen acoustic clock; imported PDF for confirmation only',
              coalesce_ms=30, match_ms=50, matching='global nearest edges, one-to-one',
              thresholds=dict(recall=.90, median_ms=10, p95_ms=25),
              previous='ROUND-09 T2: 정답 정의 결함 (signal onset over-detection)')

def tuning_input(song,level):
    item=old_input(song,level)
    refpath=SOURCE/song/f'lv{level}.reference.v2.json'
    if not refpath.exists(): refpath=SOURCE/song/f'lv{level}.reference.json'
    ref=read(refpath); ref['first_downbeat_seconds']=item['offset']
    dest=MEDIA/'inputs'/song/f'lv{level}';write(dest/'reference-overlay.json',ref)
    item.update(reference=str(dest/'reference-overlay.json'), reference_source=str(refpath))
    score=MEDIA/'pdf'/song/f'lv{level}'/'import.json'
    if score.exists():item['score']=str(score)
    return item

def coalesce(values):
    groups=[]
    for value in sorted(values):
        if groups and value-groups[-1][0]<=.030: groups[-1].append(value)
        else: groups.append([value])
    return [sum(g)/len(g) for g in groups]

def summarize(truth,predicted):
    matched=pairs(truth,predicted)
    errors=[abs(truth[i]-predicted[j])*1000 for i,j in matched]
    row=dict(**stats(errors),truth=len(truth),predicted=len(predicted),matched=len(matched),
             recall=len(matched)/len(truth) if truth else 0,
             precision=len(matched)/len(predicted) if predicted else 0)
    row['pass']=row['median_ms'] is not None and row['median_ms']<=10 and row['p95_ms']<=25 and row['recall']>=.90
    return row

def measure(item,sr):
    from scripts.round10_measure import run
    dest=MEDIA/'real'/item['song']/f"lv{item['level']}"/str(sr);dest.mkdir(parents=True,exist_ok=True)
    data,rate=sf.read(item['stem'],dtype='float32',always_2d=True);ratio=Fraction(sr,rate)
    pcm=resample_poly(data.mean(axis=1),ratio.numerator,ratio.denominator).astype('<f4')
    truth=union_times(read(item['reference']))
    cache=ROOT/'var/qa/round09/real'/item['song']/f"lv{item['level']}"/str(sr)/'offline.json'
    cached=read(cache) if cache.exists() else None;sha=digest(item['stem'])
    if cached and cached.get('method')==SIGNAL_METHOD and cached.get('source_sha256')==sha:
        signal=cached['times']
    else:signal=offline_onsets(pcm,sr)
    write(dest/'offline.json',dict(method=SIGNAL_METHOD,times=signal,source_sha256=sha))
    write(dest/'score-truth.json',dict(method=METHOD,reference_sha256=digest(item['reference']),times=truth))
    pcm_path=dest/'stem.f32';pcm.tofile(pcm_path);score=read(item['score'])
    result=run(dict(pcm=str(pcm_path),sampleRate=sr,bpm=score['bpm'],startTime=item['offset'],
                    events=events(score),output=str(dest/'output.json')),dest)
    predicted=coalesce(e['time'] for e in result['onsets'])
    row=dict(song=item['song'],level=item['level'],sample_rate=sr,**summarize(truth,predicted),
             signal_reference=summarize(signal,predicted),method=METHOD)
    write(dest/'metrics.json',row);write(OUT/'real-metrics'/item['song']/f"lv{item['level']}"/f'{sr}.json',row)
    print(item['song'],item['level'],sr,row,flush=True);return row

if __name__=='__main__':
    protection(); rows=[]
    for song,level in TUNING:
        for sr in (44100,48000):
            rows.append(measure(tuning_input(song,level),sr));write(OUT/'real-tuning.json',rows)
    protection()
