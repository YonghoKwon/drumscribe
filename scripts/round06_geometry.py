"""Notation-only replay. Selection first, commit product rules, then confirmation.

Never computes confirmation pattern F1 before the separate clock method commit.
"""
import argparse
import subprocess
from training.common import ROOT,read,write
from scripts.round06_verify import SONGS,OUT,REPORT,stem,replay,geometry,frozen
from backend.app.pipeline import beats


def run(confirm=False):
    import librosa
    import numpy as np
    import soundfile as sf
    if confirm:
        subprocess.run(['git','diff','--quiet','HEAD','--','backend','frontend'],check=True)
    selected={('shutdown',1),('cheongrok',1),('gaehwa',1),('gaehwa',2),('gaehwa',3)}
    rows=[]
    if confirm: frozen()
    for song,level in SONGS:
        if not confirm and (song,level) not in selected: continue
        audio=stem(song,level);raw=read(OUT/song/f'lv{level}/round05/final/result.json')['raw']
        samples,sr=sf.read(audio,dtype='float32',always_2d=True)
        seed=float(np.asarray(librosa.beat.beat_track(y=samples.mean(axis=1),sr=sr,trim=False)[0]).ravel()[0])
        result=replay(beats,audio,raw,OUT/song/f'lv{level}/round06/B',seed)
        ref=read(OUT/song/f'lv{level}.reference.json')
        row=dict(song=song,level=level,role='selection' if (song,level) in selected else 'confirmation',
                 geometry=geometry(ref,result),opening_removed=result['beat'].get('opening_removed'),errors=result['errors'])
        rows.append(row)
        print(song,level,row,flush=True)
    write(REPORT/('round-06-B-real.json' if confirm else 'round-06-B-selection.json'),rows)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--confirm',action='store_true');a=p.parse_args();run(a.confirm)
