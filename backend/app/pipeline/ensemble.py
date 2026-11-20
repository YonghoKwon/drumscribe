"""Frozen per-family inference. Reference files are never product inputs."""
import gc
import json
import os
import time
from backend.app import runtime


def requested(config):
    return os.environ.get('DRUMSCRIBE_TRANSCRIBER',config.get('transcription_checkpoint','original'))=='real_songs'


def selected(config):
    from backend.app.pipeline.checkpoints import resolve, file_digest
    path=runtime.ROOT/config.get('real_songs_selection','training/round05-selection.json')
    if not path.is_file():return None
    choice=json.loads(path.read_text(encoding='utf-8'))
    if any(value.startswith('finetuned-') for value in choice['composition'].values()):
        checkpoint=resolve({**config,'transcription_checkpoint':'finetuned'},mode='finetuned')
        if checkpoint['mode']!='finetuned':return None
        if checkpoint['signature']['finetune_weights_sha256']!=choice['weights_sha256']:
            raise RuntimeError('Frozen real-song checkpoint differs from runtime checkpoint')
        from pathlib import Path
        for name,expected in choice.get('checkpoint_files',{}).items():
            if file_digest(Path(checkpoint['path'])/name)!=expected:raise RuntimeError('Frozen fine-tune configuration changed')
    if any(value.startswith('original-') for value in choice['composition'].values()):
        from pathlib import Path
        original=resolve(config,mode='original')
        for name,expected in choice.get('original_files',{}).items():
            if file_digest(Path(original['path'])/name)!=expected:raise RuntimeError('Frozen original configuration changed')
    return dict(choice=choice,selection_sha256=file_digest(path))


def signature(config):
    item=selected(config)
    if item is None:return None
    return dict(version=3,strategy='family_composition',model='adt-str 1.0.0 setting-tau-0.8',
                selection_sha256=item['selection_sha256'],composition=item['choice']['composition'],
                finetune_weights_sha256=item['choice']['weights_sha256'],
                checkpoint_files=item['choice'].get('checkpoint_files',{}),original_files=item['choice'].get('original_files',{}),
                tom_postprocess='spectral_adaptive',ownership='exclusive_family_exact_duplicates_max_velocity')


def compose(variants,config):
    hats={'open_hat','closed_hat','pedal_hat'}
    unique={}
    for owner in ('rest','hat','crash'):
        for event in variants[config[owner]]:
            family='hat' if event['instrument'] in hats else 'crash' if event['instrument']=='crash' else 'rest'
            if family!=owner:continue
            key=(event['instrument'],event['onset'])
            if key not in unique or event['velocity']>unique[key]['velocity']:unique[key]=dict(event)
    return sorted(unique.values(),key=lambda e:(e['onset'],e['model_pitch']))


def transcribe(path,config):
    import soundfile as sf
    import torch
    from backend.app.pipeline.transcribe import _load_model,normalize_peak,PREPROCESSING
    from backend.app.pipeline.checkpoints import resolve, file_digest
    from backend.app.pipeline.candidates import decoded,overlap_events,weak_events,weak_onsets_only
    from backend.app.pipeline.toms import centroids,reassign
    from backend.app.pipeline.details import hat_features,reclassify_hats
    started=time.perf_counter();item=selected(config);timings={}
    if item is None:raise RuntimeError('Missing real-song selection; caller must fall back to original')
    composition=item['choice']['composition'];needed=set(composition.values());variants={}
    samples,sr=sf.read(path,dtype='float32',always_2d=True);duration=len(samples)/sr
    for mode in sorted({policy.split('-')[0] for policy in needed}):
        stage=time.perf_counter();mode_time={}
        checkpoint=resolve(config,mode=mode)['path']
        identity=tuple(file_digest(runtime.ROOT/checkpoint/name) for name in ('model.safetensors','config.json','adt_config.yaml'))
        helper=_load_model(checkpoint, identity, runtime.device())
        mode_time['load_seconds']=time.perf_counter()-stage;stage=time.perf_counter()
        wave=helper._prepare_waveform(torch.from_numpy(samples.mean(axis=1).copy()),sr)
        wave,normalization=normalize_peak(wave)
        mode_time['prepare_seconds']=time.perf_counter()-stage;stage=time.perf_counter()
        overlap=overlap_events(helper,wave,duration,decoded(helper,wave,duration))
        mode_time['primary_overlap_seconds']=time.perf_counter()-stage;stage=time.perf_counter()
        raw={0:overlap}
        if any(policy.startswith(mode+'-w1') for policy in needed):
            raw[1]=weak_onsets_only(overlap,weak_events(helper,wave,duration,overlap))
        mode_time['weak_seconds']=time.perf_counter()-stage;stage=time.perf_counter()
        for w,events in raw.items():
            if not any(policy.startswith(f'{mode}-w{w}') for policy in needed):continue
            events=reassign(events,centroids(path,events),'spectral_adaptive')
            variants[f'{mode}-w{w}h0']=events
            if f'{mode}-w{w}h1' in needed:
                variants[f'{mode}-w{w}h1']=reclassify_hats(events,'sustain050',features=hat_features(path,events))
        mode_time['detail_seconds']=time.perf_counter()-stage;stage=time.perf_counter()
        _load_model.cache_clear();del helper;gc.collect();torch.cuda.empty_cache()
        mode_time['release_seconds']=time.perf_counter()-stage;timings[mode]=mode_time
    return dict(model='adt-str 1.0.0',variant='setting-tau-0.8',inference=signature(config),
                preprocessing=dict(PREPROCESSING),normalization=normalization,device=runtime.device(),
                duration=duration,elapsed_seconds=time.perf_counter()-started,stage_timings=timings,events=compose(variants,composition))
