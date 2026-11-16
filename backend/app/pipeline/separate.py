from functools import lru_cache
from pathlib import Path
from backend.app import runtime


@lru_cache(maxsize=1)
def model():
    import torch
    from demucs.pretrained import get_model
    torch.manual_seed(0)
    return get_model('htdemucs').to(runtime.device()).eval()


def separate(path, output_dir):
    import soundfile as sf
    import torch
    import torchaudio
    from demucs.apply import apply_model
    audio, sr = sf.read(path, dtype='float32', always_2d=True)
    wave = torch.from_numpy(audio.T.copy())
    if wave.shape[0] == 1:
        wave = wave.repeat(2,1)
    elif wave.shape[0] != 2:
        wave = wave.mean(0, keepdim=True).repeat(2,1)
    separator = model()
    wave = torchaudio.functional.resample(wave, sr, separator.samplerate).to(runtime.device())
    ref = wave.mean(0)
    mean, std = ref.mean(), ref.std().clamp(min=1e-8)
    with torch.inference_mode():
        result = apply_model(separator, ((wave-mean)/std).unsqueeze(0), shifts=0,
                             split=True, overlap=.25, device=runtime.device())
    drums = result[0, separator.sources.index('drums')] * std + mean
    if not torch.isfinite(drums).all():
        raise ValueError('Demucs produced non-finite samples')
    target = Path(output_dir) / 'drums.wav'
    target.parent.mkdir(parents=True, exist_ok=True)
    sf.write(target, drums.T.cpu().numpy(), separator.samplerate, subtype='FLOAT')
    return target
