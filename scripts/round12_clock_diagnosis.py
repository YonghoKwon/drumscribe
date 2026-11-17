"""Acoustic evidence for the pichailban clock offset; never rewrite references."""
from scripts.round12_common import *
from scripts.round12_signal import sound_starts
from scripts.round08_reference import union_times
from scipy.signal import correlate,correlation_lags,resample_poly
import soundfile as sf
import numpy as np

def main():
    rows=[]
    for level in (1,2,3):
        refpath=ROOT/f'var/real/round10/inputs/pichailban/lv{level}/reference-overlay.json'
        ref=read(refpath);truth=union_times(ref);mix,rate=sf.read(SOURCE/f'pichailban/lv{level}.wav',dtype='float32',always_2d=True)
        assert rate==44100;mix=mix.mean(axis=1);stem=np.fromfile(ROOT/f'var/real/round10/real/pichailban/lv{level}/44100/stem.f32',dtype='<f4')
        mix_starts,unresolved=sound_starts(mix,rate,truth);stem_starts,stem_unresolved=sound_starts(stem,rate,truth)
        # Aggregate raw waveform cross-correlation from declared one-second
        # windows every 20 seconds; +/-100ms lag, no detector timestamps.
        lags=[]
        for t in range(20,min(int(len(mix)/rate),int(len(stem)/rate))-2,20):
            a=mix[t*rate:(t+1)*rate];b=stem[t*rate:(t+1)*rate]
            curve=correlate(b,a,mode='full',method='fft');coordinates=correlation_lags(len(b),len(a),mode='full');mask=np.abs(coordinates)<=.1*rate
            lags.append(float(coordinates[mask][np.argmax(curve[mask])]/rate*1000))
        from evaluation.clock import envelopes,correlate as clock_correlate
        tx,energy=envelopes(mix,rate);alignment=clock_correlate(ref,tx,energy)
        signed=(np.array(mix_starts)-truth)*1000;separated=(np.array(stem_starts)-truth)*1000
        row=dict(level=level,legacy_applied_ms=alignment['applied_offset_seconds']*1000,legacy_half_sixteenth_ms=alignment['half_sixteenth_seconds']*1000,spectral_template_offset_ms=alignment['best_offset_seconds']*1000,spectral_band_offsets=alignment['band_offsets'],mix_sound_grid_median_ms=float(np.median(signed)),stem_sound_grid_median_ms=float(np.median(separated)),
            mix_stem_lag_median_ms=float(np.median(lags)),mix_stem_lags_ms=lags,mix_unresolved=unresolved,stem_unresolved=stem_unresolved,
            reference_sha256=digest(refpath),evidence='same +offset in mix and stem, near-zero raw mix/stem lag indicates score clock, not separation delay')
        rows.append(row);write(MEDIA/f'clock/pichailban-lv{level}-correction.json',dict(**row,correction_seconds=row['spectral_template_offset_ms']/1000,apply_to='separate diagnostic overlay only; main T2 score matching unchanged'))
        print(row,flush=True)
    write(OUT/'pichailban-clock.json',rows)
if __name__=='__main__':main()
