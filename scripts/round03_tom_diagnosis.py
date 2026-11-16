"""Read-only acoustic diagnosis, never used for candidate reselection."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from scipy.stats import spearmanr
from evaluation.real import ROOT,read,write
from backend.app.pipeline.toms import TOMS,centroids
from scripts.round03_candidates import baseline_directory,half

def peaks(path,events):
    import soundfile as sf
    wave,sr=sf.read(path,dtype='float32',always_2d=True);wave=wave.mean(axis=1)
    result=[]
    for e in events:
        clip=wave[max(0,int((e['onset']+.02)*sr)):max(0,int((e['onset']+.16)*sr))]
        if len(clip)<16:result.append(float('nan'));continue
        hz=np.fft.rfftfreq(len(clip),1/sr);power=abs(np.fft.rfft(clip*np.hanning(len(clip))))**2
        mask=(hz>=80)&(hz<=500)
        result.append(float(hz[mask][np.argmax(power[mask])]))
    return np.array(result)

rows=[]
manifest=read(ROOT/'evaluation/datasets/band_mix.json')
for item in manifest['tracks']:
    refs=read(ROOT/item['reference']);toms=[e for e in refs if e['instrument'] in TOMS]
    cache=baseline_directory(manifest,'band_mix');stem=cache/item['id']/'drums.wav'
    if not stem.exists():stem=ROOT/'var/evaluation'/manifest['cache_set']/item['id']/'drums.wav'
    if toms:
        mix=peaks(ROOT/item['audio'],toms);sep=peaks(stem,toms)
        correlation=float(spearmanr(mix,sep).statistic) if len(toms)>2 and len(set(mix))>1 and len(set(sep))>1 else None
        preserved=int(np.sum(np.abs(np.log2(sep/mix))<=1/6))
        collide=sum(any(e['instrument']=='kick' and abs(e['onset']-t['onset'])<=.05 for e in refs) for t in toms)
        rows.append(dict(id=item['id'],split=half(item),reference_toms=len(toms),coincident_kick=collide,
                         dominant_peak_within_two_semitones=preserved,peak_rank_correlation=correlation,
                         median_mix_peak=float(np.median(mix)),median_stem_peak=float(np.median(sep))))
for song in ('shutdown','cheongrok'):
    base=ROOT/'var/real'/song
    for level in (1,2):
        ref=read(base/f'lv{level}.reference.json')
        data=read(base/f'lv{level}/{"fix-final" if song=="shutdown" else "baseline"}/result.json')
        stem=base/f'{"api-fix" if song=="shutdown" else "baseline-api"}/jobs'/data['state']['id']/'separated/drums.wav'
        events=[dict(onset=ref['first_downbeat_seconds']+(b['number']-1)*240/ref['bpm']+h['tick']*15/ref['bpm'],instrument=h['instrument']) for b in ref['bars'] for h in b['hits'] if h['instrument'] in TOMS]
        mix=peaks(base/f'lv{level}.wav',events);sep=peaks(stem,events)
        predictions=[e for e in data['raw']['events'] if e['instrument'] in TOMS]
        rows.append(dict(id=f'{song}-lv{level}',reference_toms=len(events),predicted_toms=len(predictions),
                         under_six_predicted=len(predictions)<6,
                         dominant_peak_within_two_semitones=int(np.sum(np.abs(np.log2(sep/mix))<=1/6)),
                         peak_rank_correlation=float(spearmanr(mix,sep).statistic) if len(events)>2 and len(set(mix))>1 and len(set(sep))>1 else None,
                         median_mix_peak=float(np.median(mix)),median_stem_peak=float(np.median(sep)),
                         coincident_kick=sum(any(e['instrument']=='kick' and abs(e['onset']-p['onset'])<=.05 for e in data['raw']['events']) for p in predictions)))
write(ROOT/'docs/verification/round-03-tom-diagnosis.json',dict(
    policy='Diagnostic only after choice freeze. Dominant80..500Hz peak is NOT guaranteed drum fundamental; mixture and stem comparison cannot isolate causal separation loss. No reference exclusions or reselection.',rows=rows))
print(rows)
