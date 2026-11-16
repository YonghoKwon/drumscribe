"""Acoustic-only reference clock overlay; no transcription imports or inputs.

The algorithm and all constants are committed before any real-song application.
References are read-only. This module never writes their note content.
"""
from copy import deepcopy
from math import gcd
import numpy as np

METHOD = dict(version=1, source='original decoded mix, channel mean', sample_rate=16000,
              fft=512, hop=16, bands_hz={'kick':[30,180],'snare':[180,2500]},
              envelope='positive magnitude spectral flux, band p95 normalization, Gaussian sigma10ms',
              search_seconds=[-.25,.25],step_seconds=.001,objective='equal mean of kick/snare template correlations',
              tie='nearest zero then negative',keep_original='absolute offset strictly below half a sixteenth',
              model_predictions_used=False)


def envelopes(samples, sr):
    from scipy.signal import resample_poly, stft
    from scipy.ndimage import gaussian_filter1d
    if samples.ndim==2: samples=samples.mean(axis=1)
    target=METHOD['sample_rate'];factor=gcd(int(sr),target)
    if sr!=target: samples=resample_poly(samples,target//factor,int(sr)//factor)
    f,t,z=stft(samples,fs=target,nperseg=METHOD['fft'],noverlap=METHOD['fft']-METHOD['hop'],boundary='zeros',padded=True)
    magnitude=np.abs(z)
    flux=np.maximum(0,np.diff(magnitude,axis=1,prepend=magnitude[:,:1]))
    result={}
    for name,(low,high) in METHOD['bands_hz'].items():
        e=flux[(f>=low)&(f<high)].sum(axis=0)
        scale=float(np.percentile(e,95))
        result[name]=gaussian_filter1d(e/max(scale,1e-12),sigma=10.)
    return t,result


def template(reference, family):
    names={'kick'} if family=='kick' else {'snare','side_stick'}
    step=15/reference['bpm'];first=reference['first_downbeat_seconds']
    selected=set(reference['selected_measures'])
    return np.array(sorted({first+((bar['number']-1)*16+hit['tick'])*step
        for bar in reference['bars'] if bar['number'] in selected
        for hit in bar['hits'] if hit['instrument'] in names and hit.get('tick') is not None
        and not hit.get('exclude_from_grid') and not hit.get('uncertain')
        and not any(x.get('tick')==hit['tick'] and x.get('instrument')==hit['instrument'] for x in bar.get('excluded_grid_positions',[]))}),dtype=float)


def correlate(reference,t,energy):
    offsets=np.arange(-250,251,dtype=float)/1000
    curves={}
    for family in ('kick','snare'):
        times=template(reference,family)
        # Use the same in-bounds template notes for every offset.
        times=times[(times>=t[0]+.25)&(times<=t[-1]-.25)]
        if len(times): curves[family]=np.array([np.interp(times+d,t,energy[family]).mean() for d in offsets])
    if not curves: raise ValueError('No in-bounds kick/snare reference anchors')
    objective=np.mean(list(curves.values()),axis=0)
    peak=float(objective.max())
    tied=np.flatnonzero(np.isclose(objective,peak,rtol=0,atol=1e-12))
    index=min(tied,key=lambda i:(abs(offsets[i]),offsets[i]))
    offset=float(offsets[index]);half=7.5/reference['bpm']
    applied=offset if abs(offset)>=half else 0.
    return dict(best_offset_seconds=offset,applied_offset_seconds=applied,half_sixteenth_seconds=half,
                old_first_downbeat=reference['first_downbeat_seconds'],
                new_first_downbeat=reference['first_downbeat_seconds']+applied,
                peak=peak,at_zero=float(objective[250]),boundary_peak=abs(offset)==.25,
                band_offsets={k:float(offsets[int(np.argmax(v))]) for k,v in curves.items()},
                anchors={k:len(template(reference,k)) for k in curves},
                curve=[dict(offset_seconds=float(d),score=float(v)) for d,v in zip(offsets,objective)])


def overlay(reference, correction):
    result=deepcopy(reference)
    result['first_downbeat_seconds']=correction['new_first_downbeat']
    return result
