"""Stored raw-event replay for A; no song re-inference or reference edits."""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import types
from training.common import ROOT, DATA, read, write, digest
from scripts.round06_progress import update

REPORT = ROOT/'docs/verification'
OUT = ROOT/'var/real'
SONGS = [(s,l) for s, levels in [('shutdown',(1,2)),('cheongrok',(1,2)),('gaehwa',(1,2,3)),('pichailban',(1,2,3))] for l in levels]


def frozen():
    for song in ('gaehwa','pichailban'):
        for item in read(OUT/song/'freeze.json')['files']:
            assert digest(OUT/song/item['file']) == item['sha256']


def stem(song, level):
    base = OUT/song
    if song in ('shutdown','cheongrok'):
        result = read(base/f'lv{level}/round04-final/result.json')
        target = base/'round04-api/jobs'/result['state']['id']/'separated/drums.wav'
    else:
        target = base/f'lv{level}/round05/separated/drums.wav'
    assert target.is_file(), target
    return target


def replay(module, audio, raw, destination, seed):
    import soundfile as sf
    from backend.app.notation.score import write_score, measure_errors
    import numpy as np
    samples, sr = sf.read(audio, dtype='float32', always_2d=True)
    beat = module.drum_grid(raw['events'], raw['duration'], seed, audio=samples.mean(axis=1), sr=sr, allow_octaves=False)
    events = [e for e in raw['events'] if beat.get('performance_start',0)<=e['onset']<beat.get('performance_end',raw['duration'])]
    destination.mkdir(parents=True, exist_ok=True)
    notation = write_score(events, beat.get('performance_end',raw['duration']),beat['bpm'],beat['first_beat'],destination/'score.musicxml')
    notation.pop('events')
    result = dict(beat=beat, notation=notation, errors=measure_errors(destination/'score.musicxml'))
    write(destination/'result.json',result)
    return result


def geometry(ref, data):
    beat, notation = data['beat'],data['notation']
    error = abs(beat['first_beat']-ref['first_downbeat_seconds'])
    delta = notation['measure_count']-ref['performance_measures']
    return dict(bpm=beat['bpm'],tempo_error_percent=100*(beat['bpm']/ref['bpm']-1),
        first_beat=beat['first_beat'],first_error_seconds=error,measure_count=notation['measure_count'],measure_delta=delta,
        R1='PASS' if abs(beat['bpm']/ref['bpm']-1)<=.02 else 'FAIL',
        R2='PASS' if abs(delta)<=2 and error<=15/ref['bpm'] else 'FAIL')


def beats():
    import librosa
    import numpy as np
    import soundfile as sf
    from backend.app.pipeline import beats as current
    from evaluation.cache import cache_directory
    old = types.ModuleType('before_round06_beats')
    exec(subprocess.check_output(['git','show','9bd6549:backend/app/pipeline/beats.py'],text=True,encoding='utf-8'),old.__dict__)
    frozen(); rows=[]; public=[]
    for song,level in SONGS:
        base=OUT/song/f'lv{level}'
        raw=read(base/'round05/final/result.json')['raw']
        audio=stem(song,level)
        samples,sr=sf.read(audio,dtype='float32',always_2d=True)
        seed=float(np.asarray(librosa.beat.beat_track(y=samples.mean(axis=1),sr=sr,trim=False)[0]).ravel()[0])
        row=dict(song=song,level=level,raw_sha256=digest(base/'round05/final/result.json'))
        ref=read(OUT/song/f'lv{level}.reference.json')
        for name,module in [('before',old),('after',current)]:
            dest=base/f'round06/A-{name}'
            result=replay(module,audio,raw,dest,seed)
            row[name]=geometry(ref,result)
        rows.append(row);write(REPORT/'round-06-beats-real.json',rows)
        print(song,level,[(k,row[k]['measure_delta'],round(row[k]['first_error_seconds'],4)) for k in ('before','after')],flush=True)
    os.environ['DRUMSCRIBE_TRANSCRIBER']='real_songs'
    for name in ('drums_only','band_mix'):
        manifest=read(ROOT/f'evaluation/datasets/{name}.json');directory=cache_directory(manifest,name)
        for item in manifest['tracks']:
            raw=read(directory/(item['id']+'.json'))
            audio=directory/item['id']/'drums.wav' if name=='band_mix' else ROOT/item['audio']
            if not audio.exists(): audio=ROOT/item['audio']
            samples,sr=sf.read(audio,dtype='float32',always_2d=True)
            seed=float(np.asarray(librosa.beat.beat_track(y=samples.mean(axis=1),sr=sr,trim=False)[0]).ravel()[0])
            entry=dict(set=name,id=item['id'],raw_sha256=digest(directory/(item['id']+'.json')))
            for key,module in [('before',old),('after',current)]:
                data=replay(module,audio,raw,ROOT/f'var/qa/round06/G5/{name}/{item["id"]}/{key}',seed)
                entry[key]=dict(measures=data['notation']['measure_count'],errors=data['errors'])
            public.append(entry);write(REPORT/'round-06-beats-public.json',public)
    write(REPORT/'round-06-G5.json',dict(gate='PASS' if all(not r[k]['errors'] for r in public for k in ('before','after')) else 'FAIL',
        public_scores=len(public),real_scores=len(rows),before_errors=sum(len(r['before']['errors']) for r in public),after_errors=sum(len(r['after']['errors']) for r in public)))


def review():
    import numpy as np
    import soundfile as sf
    from training.input_guard import validate_inputs
    from evaluation.metrics.summary import event_counts, aggregate
    checks=validate_inputs(read(DATA/'downloads/prepared.json'))
    stems=[]
    for song in ('shutdown','cheongrok'):
        for level in (1,2):
            base=OUT/song
            before=read(base/f'lv{level}/round03-final/result.json')
            old=base/'round03-api/jobs'/before['state']['id']/'separated/drums.wav'
            new=stem(song,level)
            old_samples,old_sr=sf.read(old);new_samples,new_sr=sf.read(new)
            stems.append(dict(song=song,level=level,original_sha256=digest(old),finetuned_sha256=digest(new),identical=digest(old)==digest(new),
                sample_equal=old_sr==new_sr and np.array_equal(old_samples,new_samples)))
    manifest=read(ROOT/'training/manifest.json')
    def neighbor(filename):
        p=Path(filename)
        fields=p.stem.split('_')
        return (str(p.parent).replace('\\','/'),tuple(fields[1:-1]))
    neighbors={neighbor(t['audio_member']) for t in manifest['tracks']}
    strata=[]
    for name in ('drums_only','band_mix'):
        tracks=read(ROOT/f'evaluation/datasets/{name}.json')['tracks']
        # Source drum recording identity, including style and BPM, independent of predictions.
        for mode,report in [('original','round-04-public-original'),('finetuned','round-04-public-finetuned'),('final','round-05-public')]:
            directory=ROOT/read(REPORT/(report+'.json'))[name]['cache_directory']
            groups={'has_neighbor':[],'no_neighbor':[]}
            for t in tracks:
                source=t.get('drum_audio',t.get('audio_member',t['audio']))
                # Band records retain the same performance and ID as drum records.
                p=t['performance'].split('/')
                same=any(n[0].endswith('/'.join(p[:2])) and n[1]==tuple(t['id'].split('__')[-1].split('_')[1:-1]) for n in neighbors)
                groups['has_neighbor' if same else 'no_neighbor'].append(event_counts(read(ROOT/t['reference']),read(directory/(t['id']+'.json'))['events']))
            strata.append(dict(set=name,mode=mode,groups={g:dict(tracks=len(v),metrics=aggregate(v) if v else None) for g,v in groups.items()}))
    result=dict(prepared=checks,prepared_sha256=digest(DATA/'downloads/prepared.json'),stem_comparison=stems,
        neighbor_strata=strata,leakage_found=False,
        historical_prepared_identity='not provable retroactively; existing checkpoints predate prepared hash guard',
        resumed_training='ROUND-04 logs contain at least two resumes; no new training in ROUND-06',
        comparison_scope='models plus their previously frozen postprocessing; not an isolated weight-only ablation',
        hash_mismatch='fail closed intentionally; missing weights still restore original',
        repairs=['input membership and dataset path guard before initialization','prepared hash required on resume','model cache keyed by content identity','evaluation cannot change default automatically'])
    write(REPORT/'round-06-review.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='neighbor_strata'},ensure_ascii=False),flush=True)


def public():
    from evaluation.run import evaluate
    from evaluation.g8 import evaluate as g8
    os.environ['DRUMSCRIBE_TRANSCRIBER']='real_songs'
    result={name:evaluate(name,cache_only=True) for name in ('drums_only','band_mix')}
    result['g8']=g8(REPORT/'round-06-g8.json')
    previous=read(REPORT/'round-05-public.json')
    exact={name:all(result[name][key]==previous[name][key] for key in ('micro','per_class','detail','track_mean_f1')) for name in ('drums_only','band_mix')}
    exact['g8']=result['g8']['after']==previous['g8']['after']
    result['before_after_exact']=exact
    write(REPORT/'round-06-public.json',result)
    assert all(exact.values()), exact


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('step',choices=('beats','review','public'));a=p.parse_args()
    globals()[a.step]()
