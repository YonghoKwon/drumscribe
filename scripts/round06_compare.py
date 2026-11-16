"""Three previously frozen configurations, after acoustic clock correction only.

Consumes stored raw predictions, never reselects a configuration or checkpoint.
"""
from collections import defaultdict
from training.common import ROOT,read,write,digest
from scripts.round06_verify import SONGS,OUT,REPORT,stem,replay,geometry
from scripts.round06_clock import barrier


def result_path(song,level,mode):
    base=OUT/song/f'lv{level}'
    if mode=='final':return base/'round05/final/result.json'
    if song in ('shutdown','cheongrok'):
        return base/('round03-final' if mode=='original' else 'round04-final')/'result.json'
    return base/'round05'/('original-w1h1' if mode=='original' else 'finetuned-w0h0')/'result.json'


def pool(values):
    tp=sum(v['tp'] for v in values);fp=sum(v['fp'] for v in values);fn=sum(v['fn'] for v in values)
    return dict(tp=tp,fp=fp,fn=fn,reference=sum(v['reference'] for v in values),f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None)


def main():
    import librosa
    import numpy as np
    import soundfile as sf
    from evaluation.real import assess
    from backend.app.pipeline import beats
    barrier()
    target=REPORT/'round-06-corrected-real.json'
    if target.exists():raise RuntimeError('Three-configuration measurement already complete; use its report, do not reselect')
    old={(r['song'],r['level']):r for r in read(REPORT/'round-05-real.json')}
    rows=[]
    for song,level in SONGS:
        ref=read(OUT/song/f'lv{level}/round06/clock/reference-overlay.json')
        audio=stem(song,level);samples,sr=sf.read(audio,dtype='float32',always_2d=True)
        seed=float(np.asarray(librosa.beat.beat_track(y=samples.mean(axis=1),sr=sr,trim=False)[0]).ravel()[0])
        row=dict(song=song,level=level,role=old[song,level]['role'],
                 label='시계 보정 후 재측정' if song=='pichailban' else '시계 보정 후',before_round05=old[song,level])
        for mode in ('original','finetuned','final'):
            path=result_path(song,level,mode);raw=read(path)['raw']
            dest=OUT/song/f'lv{level}/round06/D-{mode}'
            data=replay(beats,audio,raw,dest,seed)
            row[mode]=dict(metrics=assess(ref,raw,data['beat'],data['notation']),geometry=geometry(ref,data),
                           raw_sha256=digest(path),notation_errors=data['errors'])
        rows.append(row);write(OUT/'round06-corrected-partial.json',rows)
        print(song,level,{m:round(row[m]['metrics']['all_micro']['f1'],6) for m in ('original','finetuned','final')},flush=True)
    write(target,rows)
    gates={};pooled=[]
    for mode in ('original','finetuned','final'):
        r3=[];r6=[]
        for row in rows:
            metrics=row[mode]['metrics']
            if row['role']=='confirmation':
                for name,threshold in [('kick',.8),('snare',.8),('hat',.65)]:
                    v=metrics['grid_f1'][name]
                    r3.append(dict(song=row['song'],level=row['level'],instrument=name,threshold=threshold,**v,
                                   gate='PASS' if v['f1'] is not None and v['f1']>=threshold else 'FAIL'))
            if (row['song'],row['level']) in {('cheongrok',2),('pichailban',2),('pichailban',3)}:
                for name in ('open_hat','crash','ride','tom'):
                    v=metrics['grid_f1'][name]
                    r6.append(dict(song=row['song'],level=row['level'],instrument=name,threshold=.5,**v,
                                   gate='sample<30' if v['reference']<30 else 'PASS' if v['f1'] is not None and v['f1']>=.5 else 'FAIL'))
                v=metrics['partitions']['fill']['micro']
                r6.append(dict(song=row['song'],level=row['level'],instrument='fill',threshold=.5,**v,
                               gate='PASS' if v['f1'] is not None and v['f1']>=.5 else 'FAIL'))
        gates[mode]=dict(R1='PASS' if all(r[mode]['geometry']['R1']=='PASS' for r in rows) else 'FAIL',
                        R2='PASS' if all(r[mode]['geometry']['R2']=='PASS' for r in rows) else 'FAIL',
                        R3='PASS' if all(r['gate']=='PASS' for r in r3) else 'FAIL',
                        R6='PASS' if all(r['gate']!='FAIL' for r in r6) else 'FAIL',r3_details=r3,r6_details=r6)
    for song in ('shutdown','cheongrok','gaehwa','pichailban'):
        songrows=[r for r in rows if r['song']==song]
        entry=dict(song=song,configurations={})
        for mode in ('original','finetuned','final'):
            entry['configurations'][mode]=dict(all_micro=pool([r[mode]['metrics']['all_micro'] for r in songrows]),
                instruments={name:pool([r[mode]['metrics']['grid_f1'][name] for r in songrows]) for name in ('kick','snare','hat','open_hat','closed_hat','pedal_hat','crash','ride','high_tom','mid_tom','floor_tom','tom')})
        pooled.append(entry)
    write(REPORT/'round-06-comparison-summary.json',dict(gates=gates,songs=pooled,configuration_reselected=False,
        default='original',source='stored ROUND-03/04/05 raw predictions; current notation; precommitted acoustic overlays'))
    barrier()


if __name__=='__main__':main()
