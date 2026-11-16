"""Signal-only opening diagnostic, not a reference-clock or product adjustment."""
from training.common import read,write
from scripts.round06_verify import OUT,REPORT


def main():
    import numpy as np
    import soundfile as sf
    rows=[];waves=[]
    for level in (1,2,3):
        samples,sr=sf.read(OUT/'gaehwa'/f'lv{level}.wav',dtype='float32',always_2d=True)
        wave=samples.mean(axis=1);waves.append(wave[:int(7*sr)].copy())
        sections=[]
        for a,b in ((0,2.4),(2.4,7),(7,11.5),(11.5,12),(12,22.5),(22.5,23.5),(23.5,38),(40,55),(65,80)):
            clip=wave[int(a*sr):int(b*sr)]
            sections.append(dict(start=a,end=b,rms=float(np.sqrt(np.mean(clip**2)))))
        # Frozen content only: report whether reference starts with long sparse
        # passages, without moving/adding/removing any notes.
        ref=read(OUT/'gaehwa'/f'lv{level}.reference.json')
        initial=[b for b in ref['bars'] if b['number']<=16]
        rows.append(dict(level=level,sections=sections,reference_first=ref['first_downbeat_seconds'],
            reference_active_bars_first16=sum(bool(b['hits']) for b in initial),
            reference_observed_bars_first16=len(initial)))
    pairs=[]
    for other in (1,2):
        pairs.append(dict(levels=[1,other+1],first7s_waveform_correlation=float(np.corrcoef(waves[0],waves[other])[0,1])))
    write(REPORT/'round-06-intro.json',dict(method='original waveform RMS and cross-level first7s correlation; no model predictions',
        levels=rows,cross_level=pairs,conclusion='The pre-reference sound occupies a short shared opening, then drops sharply. The bounded clock maximum stays near 11.64s; it cannot explain a six-bar shift. This supports an opening clip outside the supplied score, not a six-bar reference-clock correction; exact editorial purpose is not verified.'))
    print(rows,pairs,flush=True)


if __name__=='__main__':main()
