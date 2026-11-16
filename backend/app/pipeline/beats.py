from backend.app import runtime
import json
import math


def track(path):
    import numpy as np
    import soundfile as sf
    audio, sr = sf.read(path, dtype='float32', always_2d=True)
    audio = audio.mean(axis=1)
    config = json.loads((runtime.ROOT / 'docs/runtime-config.json').read_text(encoding='utf-8'))
    warning = None
    if config['beat_tracker'] == 'beat-this':
        try:
            import torch
            from beat_this.inference import Audio2Beats
            beats, downbeats = Audio2Beats(checkpoint_path='final0', device=runtime.device(), dbn=False)(torch.from_numpy(audio), sr)
            intervals = np.diff(beats)
            bpm = float(60/np.median(intervals)) if len(intervals) else 120.0
            return {'bpm': bpm, 'first_beat': float(downbeats[0]) if len(downbeats) else 0.0, 'beats': list(map(float,beats)), 'tracker': 'beat-this', 'manual_first_beat': False}
        except Exception:
            warning = 'beat-this failed; librosa fallback, set first downbeat manually'
    import librosa
    if len(audio) < sr or float(np.max(np.abs(audio), initial=0)) < 1e-7:
        bpm, beats = 120.0, []
    else:
        tempo, frames = librosa.beat.beat_track(y=audio, sr=sr, trim=False)
        bpm = float(np.asarray(tempo).ravel()[0])
        beats = librosa.frames_to_time(frames, sr=sr).tolist()
    if not math.isfinite(bpm) or bpm <= 0:
        bpm = 120.0
    return {'bpm': bpm, 'first_beat': 0.0, 'beats': beats, 'tracker': 'librosa',
            'manual_first_beat': True, 'warning': warning or config.get('beat_fallback_reason')}
