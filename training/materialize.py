"""Cache product-compatible audio and fixed original/stem pairs without references."""
import gc
import math
import shutil
import sys
import time
from pathlib import Path
from training.common import ROOT, DATA, CONFIG, read, write, digest, order, assert_idle
from training.data import load_wave
from training.progress import update


def prepare():
    import numpy as np
    import soundfile as sf
    manifest=read(ROOT/'training/manifest.json')
    integrity=read(DATA/'downloads/integrity.json')
    rows=[];last_report=0
    for i,row in enumerate(manifest['tracks']):
        row=dict(row)
        for kind in ('audio','midi'):
            path=ROOT/row[kind];key=str(path.relative_to(ROOT))
            if not path.exists() or key not in integrity or digest(path)!=integrity[key]['sha256']:
                raise RuntimeError('Source integrity mismatch: '+key)
        dest=DATA/'audio/processed'/Path(row['audio_member']).with_suffix('.wav')
        if not dest.exists():
            wave=load_wave(str(ROOT/row['audio'])).numpy()
            dest.parent.mkdir(parents=True,exist_ok=True)
            sf.write(dest,wave,24000,subtype='FLOAT')
        row['original_audio']=row['audio'];row['audio']=dest.relative_to(ROOT).as_posix()
        rows.append(row)
        if time.monotonic()-last_report>900:
            update('B',f'CPU 음원 준비 {i+1}/{len(manifest["tracks"])}. 원음SHA 검증·24kHz/mono/full-clip peak 정규화. GPU 작업 없음.',step=i+1,total=len(manifest['tracks']))
            last_report=time.monotonic()
    write(DATA/'downloads/prepared.json',{**manifest,'tracks':rows})
    load_wave.cache_clear()
    return rows


def stems():
    import numpy as np
    import soundfile as sf
    import torch
    import torchaudio
    from backend.app.pipeline.separate import separate, model
    backing=read(ROOT/'training/backing.json')
    cfg=read(CONFIG)
    torch.cuda.set_per_process_memory_fraction(cfg['cuda_allocator_limit_gib']*1024**3/torch.cuda.get_device_properties(0).total_memory)
    torch.cuda.reset_peak_memory_stats()
    manifest=read(DATA/'downloads/prepared.json')
    for partition in ('train','validation'):
        rows=sorted([r for r in manifest['tracks'] if r['partition']==partition],key=lambda r:order('stem:'+r['audio_member']))
        planned=sum(r['duration'] for r in rows)*cfg['stem_fraction']
        selected=[];duration=0
        for r in rows:
            selected.append(r);duration+=r['duration']
            if duration>=planned:break
        backs=[b for b in backing['tracks'] if b['partition']==partition]
        print('Stem plan',partition,len(selected),duration/3600,'hours',flush=True)
        for i,row in enumerate(selected):
            assert_idle()
            out=DATA/'stems/pairs'/Path(row['audio_member']).with_suffix('')
            target=out/'drums.wav'
            back=backs[i%len(backs)]
            if not target.exists():
                audio,sr=sf.read(ROOT/row['original_audio'],dtype='float32',always_2d=True)
                accompaniment,ar=sf.read(ROOT/back['path'],dtype='float32',always_2d=True)
                if ar!=sr:accompaniment=torchaudio.functional.resample(torch.from_numpy(accompaniment.T.copy()),ar,sr).T.numpy()
                if audio.shape[1]==1:audio=np.repeat(audio,2,axis=1)
                if accompaniment.shape[1]==1:accompaniment=np.repeat(accompaniment,2,axis=1)
                accompaniment=np.tile(accompaniment,(math.ceil(len(audio)/len(accompaniment)),1))[:len(audio)]
                mixed=audio+.5*accompaniment
                mixed=.95*mixed/max(1.,float(np.max(np.abs(mixed))))
                out.mkdir(parents=True,exist_ok=True);mix=out/'mix.wav';sf.write(mix,mixed,sr,subtype='FLOAT')
                separate(mix,out)
                if torch.cuda.max_memory_reserved()>cfg['gpu_budget_gb']*1_000_000_000:
                    raise RuntimeError('Stem preparation exceeded GPU budget')
                mix.unlink()  # temporary authorized dataset mixture; never user material
            row['stem']=target.relative_to(ROOT).as_posix();row['backing_song']=back['song']
            row['stem_sha256']=digest(target)
            from training.memory import check
            if i==0 or (i+1)%25==0:
                print('Stem Windows dedicated VRAM',check(cfg),flush=True)
            write(DATA/'downloads/prepared.json',manifest)
            print('stem',partition,i+1,len(selected),row['performance'],flush=True)
            update('B',f'고정 htdemucs stem 준비 {partition} {i+1}/{len(selected)}, 약{duration/3600:.3f}h. shifts0/overlap.25/backing gain.5; train·validation 반주곡도 분리.',step=i+1,total=len(selected))
    report=dict(train_stem_hours=sum(t['duration'] for t in manifest['tracks'] if t['partition']=='train' and t.get('stem'))/3600,
                validation_stem_hours=sum(t['duration'] for t in manifest['tracks'] if t['partition']=='validation' and t.get('stem'))/3600,
                stem_pairs=sum(bool(t.get('stem')) for t in manifest['tracks']),htdemucs='pinned product model/shifts0/overlap.25',
                train_probability='.5 original/.5 stem for paired recordings; remaining recordings original',
                max_reserved_bytes=torch.cuda.max_memory_reserved(),max_allocated_bytes=torch.cuda.max_memory_allocated(),
                manifest_sha256=digest(ROOT/'training/manifest.json'),backing_sha256=digest(ROOT/'training/backing.json'))
    write(DATA/'downloads/pairs.json',report)
    model.cache_clear();gc.collect();torch.cuda.empty_cache()
    print(report,flush=True)


if __name__=='__main__':
    p=sys.argv[1] if len(sys.argv)>1 else 'all'
    if p in ('all','audio'):prepare()
    if p in ('all','stems'):stems()
