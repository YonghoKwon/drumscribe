import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
import json
import subprocess
import time
import numpy as np
import soundfile as sf
import torch
import torchaudio

report = {'python': sys.version, 'torch': torch.__version__, 'torchaudio': torchaudio.__version__, 'device': runtime.device()}
if report['device'] == 'cuda':
    a = torch.ones((512, 512), device='cuda')
    report['cuda_matmul'] = float((a @ a)[0, 0])
    report['gpu'] = torch.cuda.get_device_name(0)
else:
    report['cuda_matmul'] = None
source = next((runtime.ROOT / 'evaluation/datasets/egmd/downloads').glob('*.wav'))
audio, sr = sf.read(source, dtype='float32', always_2d=True)
audio = audio[:sr*10].mean(axis=1)
sf.write(runtime.VAR / 'tmp/smoke-10s.wav', audio, sr)
report['audio'] = {'source': source.name, 'samples': len(audio), 'sample_rate': sr, 'seconds': len(audio)/sr}
report['ffmpeg'] = subprocess.check_output([str(runtime.BIN / 'ffmpeg.exe'), '-version'], text=True).splitlines()[0]
sys.path.insert(0, str(runtime.VAR / 'models/adt-str-source'))
from adt_transcriber import ADTTranscriber
t = time.perf_counter()
transcriber = ADTTranscriber.from_pretrained(str(runtime.VAR / 'models/adt-str'), variant='setting-tau-0.8', device=runtime.device())
wave = transcriber._prepare_waveform(torch.from_numpy(audio), sr)
notes = transcriber._transcribe_waveform(wave)
report['adt_str'] = {'seconds': time.perf_counter()-t, 'notes': len(notes), 'pitches': sorted(set(notes[:,2].int().tolist())) if len(notes) else []}
print(json.dumps(report, indent=2), flush=True)
del transcriber, wave, notes
torch.cuda.empty_cache()
from beat_this.inference import Audio2Beats
t = time.perf_counter()
try:
    beats, downbeats = Audio2Beats(checkpoint_path='final0', device=runtime.device(), dbn=False)(torch.from_numpy(audio), sr)
    report['beat_this'] = {'seconds': time.perf_counter()-t, 'beats': len(beats), 'downbeats': len(downbeats), 'fallback': None}
except Exception as exc:
    import librosa
    tempo, frames = librosa.beat.beat_track(y=audio, sr=sr, trim=False)
    beats = librosa.frames_to_time(frames, sr=sr)
    report['beat_this'] = {'seconds': time.perf_counter()-t, 'beats': len(beats), 'fallback': 'librosa + manual first beat', 'error_type': type(exc).__name__, 'error': str(exc), 'bpm': float(np.asarray(tempo).ravel()[0])}
print(json.dumps(report['beat_this']), flush=True)
torch.cuda.empty_cache()
from demucs.pretrained import get_model
from demucs.apply import apply_model
t = time.perf_counter()
model = get_model('htdemucs').to(runtime.device()).eval()
wave = torchaudio.functional.resample(torch.from_numpy(audio).repeat(2,1), sr, model.samplerate).to(runtime.device())
ref = wave.mean(0)
mean, std = ref.mean(), ref.std().clamp(min=1e-8)
with torch.inference_mode():
    stems = apply_model(model, ((wave-mean)/std).unsqueeze(0), device=runtime.device(), shifts=0, split=True)
drums = stems[0, model.sources.index('drums')] * std + mean
report['demucs'] = {'seconds': time.perf_counter()-t, 'shape': list(drums.shape), 'finite': bool(torch.isfinite(drums).all()), 'rms': float(drums.square().mean().sqrt())}
(runtime.ROOT / 'docs/smoke-models.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
print(json.dumps(report, indent=2), flush=True)
