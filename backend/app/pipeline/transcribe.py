from backend.app import runtime
from functools import lru_cache
import json
import sys
import time

PREPROCESSING = {'version': 1, 'mono': 'channel_mean', 'resample': 'adt_prepare_waveform',
                 'normalization': 'full_clip_absolute_peak', 'target_peak': 1.0,
                 'minimum_peak': 1e-5, 'below_minimum': 'leave_unchanged'}


def normalize_peak(waveform):
    """Normalize after mono/resampling; never amplify silence or near-zero noise."""
    import torch
    if not torch.isfinite(waveform).all():
        raise ValueError('Audio contains non-finite samples')
    peak = float(waveform.abs().max()) if waveform.numel() else 0.0
    gain = 1.0 / peak if peak >= PREPROCESSING['minimum_peak'] else 1.0
    return waveform * gain, {'input_peak': peak, 'gain': gain}


@lru_cache(maxsize=1)
def _load_model(checkpoint, identity=None, device=None):
    import torch
    torch.manual_seed(0)
    sys.path.insert(0, str(runtime.VAR / 'models/adt-str-source'))
    from adt_transcriber import ADTTranscriber
    return ADTTranscriber.from_pretrained(checkpoint, device=device or runtime.device())


def model():
    from backend.app.pipeline.checkpoints import effective_config
    config=json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    from backend.app.pipeline.checkpoints import file_digest
    selected = effective_config(config)[1]
    identity = tuple(file_digest(runtime.ROOT / selected['path'] / name) for name in ('model.safetensors','config.json','adt_config.yaml'))
    return _load_model(selected['path'], identity, runtime.device())


def inference_signature(strategy=None):
    config=json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    from backend.app.pipeline.ensemble import requested,signature
    if requested(config):
        composition=signature(config)
        if composition is not None:
            return composition
    from backend.app.pipeline.checkpoints import effective_config
    config,checkpoint=effective_config(config)
    if strategy is None:
        strategy=config.get('transcription_strategy','peak08')
        # Keep the persisted strategy readable by an already-running ROUND-02
        # server; only the updated code interprets the optional detail policy.
        if strategy=='weak' and config.get('secondary_hat_policy')=='onsets_only':
            strategy='weak_onsets'
    if strategy not in ('peak08','overlap','weak','weak_onsets','hybrid','overlap_hybrid'):
        raise ValueError('Unknown transcription_strategy')
    enabled=bool(config.get('adtof_enabled',False))
    if 'hybrid' in strategy and not enabled:
        strategy='overlap' if strategy=='overlap_hybrid' else 'peak08'
    signature = {'version':2,'strategy':strategy,
            'overlap_seconds':1.28 if strategy in ('overlap','weak','weak_onsets','overlap_hybrid') else 0.,
            'weak_compression':'signed_sqrt+original_flux_confirmation' if strategy in ('weak','weak_onsets') else None,
            'secondary_hat_articulation':'closed_only' if strategy=='weak_onsets' else None,
            'model':'adt-str 1.0.0 setting-tau-0.8',
            'tom_postprocess':config.get('tom_postprocess','identity'),
            'adtof_enabled':enabled and 'hybrid' in strategy,
            'adtof_thresholds':[.22,.24,.32,.22,.30] if enabled and 'hybrid' in strategy else None}
    detail = config.get('hat_postprocess', 'identity')
    if detail not in ('identity', 'sustain050'):
        raise ValueError('Unknown hat_postprocess')
    if detail != 'identity':
        signature['hat_postprocess'] = detail
    if strategy=='weak_onsets' and checkpoint['mode']=='original':
        signature['quiet_intro']='local_peak16_flux_v1'
    signature.update(checkpoint['signature'])
    return signature


def transcribe(path, *, strategy=None, incremental=True):
    config=json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    from backend.app.pipeline.ensemble import requested,selected,transcribe as ensemble_transcribe
    if requested(config) and selected(config) is not None:
        return ensemble_transcribe(path,config)
    import soundfile as sf
    import torch
    started = time.perf_counter()
    samples, sr = sf.read(path, dtype='float32', always_2d=True)
    # model() resolves the effective original fallback for missing compositions.
    transcriber = model()
    waveform = transcriber._prepare_waveform(torch.from_numpy(samples.mean(axis=1)), sr)
    waveform, normalization = normalize_peak(waveform)
    from backend.app.pipeline.candidates import note_events, compressed_wave
    duration = len(samples) / sr
    signature = inference_signature(strategy)
    selected = signature['strategy']
    shifted = secondary = None
    if incremental:
        from backend.app.pipeline.adt_decode import decode_sources
        waves = {'base': waveform}
        if selected in ('overlap', 'weak', 'weak_onsets', 'overlap_hybrid'):
            shift = transcriber.input_sec / 2
            if duration > shift:
                waves['shift'] = waveform[:, int(shift * transcriber.sample_rate):]
        if selected in ('weak', 'weak_onsets'):
            compressed = compressed_wave(waveform)
            if compressed is not None:
                waves['weak'] = compressed
        decoded = decode_sources(transcriber, waves, config.get(
            'transcription_batch_size', transcriber.cfg.get('inference', {}).get('batch_size', 8)))
        notes = decoded['base']
        if 'shift' in decoded:
            shifted = note_events(decoded['shift'], duration, shift)
        if 'weak' in decoded:
            secondary = note_events(decoded['weak'], duration)
    else:
        notes = transcriber._transcribe_waveform(waveform)
    events = note_events(notes, duration)
    if selected != 'peak08':
        from backend.app.pipeline.candidates import overlap_events, weak_events, weak_onsets_only, hybrid_events, adtof_events
        if selected in ('overlap','weak','weak_onsets','overlap_hybrid'):
            events=overlap_events(transcriber,waveform,duration,events,shifted=shifted)
        if selected in ('weak','weak_onsets'):
            overlap=events
            events=weak_events(transcriber,waveform,duration,overlap,secondary=secondary)
            if selected=='weak_onsets':
                if signature.get('quiet_intro'):
                    from backend.app.pipeline.candidates import recover_quiet_intro
                    events=recover_quiet_intro(transcriber,waveform,events)
                events=weak_onsets_only(overlap,events)
        if selected in ('hybrid','overlap_hybrid'):
            events=hybrid_events(events,adtof_events(path))
        events=[e for e in events if 0 <= e['onset'] < duration]
    if signature['tom_postprocess'] != 'identity':
        from backend.app.pipeline.toms import TOMS, centroids, reassign
        if any(e['instrument'] in TOMS for e in events):
            events=reassign(events,centroids(path,events),signature['tom_postprocess'])
    if signature.get('hat_postprocess', 'identity') != 'identity':
        from backend.app.pipeline.details import hat_features, reclassify_hats
        events = reclassify_hats(events, signature['hat_postprocess'], features=hat_features(path, events))
    return {'model': 'adt-str 1.0.0', 'variant': 'setting-tau-0.8',
            'inference':signature,
            'preprocessing': dict(PREPROCESSING), 'normalization': normalization,
            'device': runtime.device(), 'duration': duration,
            'elapsed_seconds': time.perf_counter()-started,
            'events': sorted(events, key=lambda e: (e['onset'], e['model_pitch']))}
