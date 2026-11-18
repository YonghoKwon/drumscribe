from pathlib import Path
import subprocess
from backend.app import runtime

MAX_DURATION = 600


def decode(source, destination, *, channels=2, rate=44100):
    destination = Path(destination)
    # Read at most limit+1 seconds, then reject a long recording instead of silently truncating it.
    command = [str(runtime.BIN / 'ffmpeg.exe'),'-nostdin','-hide_banner','-loglevel','error',
               '-y','-protocol_whitelist','file,pipe','-format_whitelist','wav,mp3,mov,flac,ogg,aac,matroska,webm',
               '-i',str(source),'-t',str(MAX_DURATION+1),'-vn','-ac',str(channels),'-ar',str(rate),
               '-c:a','pcm_f32le',str(destination)]
    result = subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=120)
    if result.returncode:
        raise ValueError('Audio decode failed. Use a valid WAV, MP3, M4A, MP4, FLAC, OGG or WebM audio file.')
    import soundfile as sf
    info = sf.info(destination)
    if info.duration <= 0 or info.duration > MAX_DURATION:
        raise ValueError(f'Audio duration must be greater than zero and at most {MAX_DURATION} seconds.')
    return destination
