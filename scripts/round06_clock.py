"""Apply the precommitted acoustic method once; cache immutable local overlays."""
import gc
import subprocess
from training.common import ROOT,read,write,digest
from scripts.round06_verify import SONGS,OUT,REPORT,frozen,geometry
from evaluation.clock import METHOD,envelopes,correlate,overlay

METHOD_COMMIT='a4b0bd0'


def barrier():
    subprocess.run(['git','merge-base','--is-ancestor',METHOD_COMMIT,'HEAD'],check=True)
    subprocess.run(['git','diff','--quiet',METHOD_COMMIT,'--','evaluation/clock.py','docs/ai/results/ROUND-06-clock-method.md'],check=True)
    frozen()


def main():
    import numpy as np
    import soundfile as sf
    barrier();rows=[]
    for song,level in SONGS:
        refpath=OUT/song/f'lv{level}.reference.json';reference=read(refpath)
        audio=OUT/song/f'lv{level}.wav'
        dest=OUT/song/f'lv{level}/round06/clock';dest.mkdir(parents=True,exist_ok=True)
        identity=dict(reference_sha256=digest(refpath),audio_sha256=digest(audio),method_sha256=digest(ROOT/'evaluation/clock.py'),method_commit=METHOD_COMMIT)
        cache=dest/'correction.json'
        if cache.exists():
            data=read(cache)
            assert data['identity']==identity,'Clock cache identity changed; no refitting allowed'
        else:
            samples,sr=sf.read(audio,dtype='float32',always_2d=True)
            t,energy=envelopes(samples,sr)
            correction=correlate(reference,t,energy)
            data=dict(identity=identity,method=METHOD,correction=correction)
            write(cache,data)
            if song=='gaehwa':
                # Signal-only evidence, no transcription predictions.
                bins=[]
                for start in np.arange(0,40,.25):
                    clip=samples[int(start*sr):int((start+.25)*sr)]
                    mask=(t>=start)&(t<start+.25)
                    bins.append(dict(start=float(start),rms=float(np.sqrt(np.mean(clip**2))),
                        onset={k:float(v[mask].mean()) for k,v in energy.items()}))
                write(dest/'intro-signal.json',bins)
            del samples,t,energy;gc.collect()
        corrected=overlay(reference,data['correction'])
        assert {k:v for k,v in corrected.items() if k!='first_downbeat_seconds'}=={k:v for k,v in reference.items() if k!='first_downbeat_seconds'}
        write(dest/'reference-overlay.json',corrected)
        assert digest(refpath)==identity['reference_sha256']
        before=read(OUT/song/f'lv{level}/round06/B/result.json')
        summary={k:v for k,v in data['correction'].items() if k!='curve'}
        row=dict(song=song,level=level,label='after clock correction measurement' if song=='pichailban' else 'acoustic clock correction',
                 identity=identity,correction=summary,geometry=geometry(corrected,before),reference_notes_unchanged=True)
        rows.append(row);write(REPORT/'round-06-clock.json',rows)
        print(song,level,summary,'R2',row['geometry']['R2'],flush=True)
    barrier()


if __name__=='__main__': main()
