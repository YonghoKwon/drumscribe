"""Approved fallback: public sample-rendered MIDI + public non-drum stems, fixed gains."""
import hashlib
import json
from pathlib import Path
import subprocess
import struct
import sys
from urllib.request import urlopen
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.instruments import EGMD_PITCH, INSTRUMENTS
import numpy as np
import pretty_midi
import soundfile as sf
import scipy.signal

base = runtime.ROOT / 'evaluation/datasets/band_synthetic_fix_a'
base.mkdir(parents=True,exist_ok=True)
manifest_path = runtime.ROOT / 'evaluation/datasets/band_mix.json'
frozen = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else None
archive_path = runtime.ROOT / 'evaluation/datasets/star/downloads/STAR_Drums_preview.zip'
if not archive_path.exists():
    archive_path.parent.mkdir(parents=True,exist_ok=True)
    with urlopen('https://zenodo.org/records/15690078/files/STAR_Drums_preview.zip?download=1', timeout=120) as source:
        archive_path.write_bytes(source.read())
assert hashlib.md5(archive_path.read_bytes()).hexdigest() == '1feacdce05f963db0e6ce1d3a5aa35fc'
sf_source = runtime.VAR / 'models/generaluser-gs'
source_revision = '684543d5e5efaef08d02be50dcda8d552478fa60'
if not sf_source.exists():
    subprocess.run(['git','clone','https://github.com/mrbumpy409/GeneralUser-GS.git',str(sf_source)],check=True)
    subprocess.run(['git','-C',str(sf_source),'checkout',source_revision],check=True)
if subprocess.check_output(['git','-C',str(sf_source),'rev-parse','HEAD'],text=True).strip() != source_revision:
    raise RuntimeError('GeneralUser source revision mismatch')
soundfont = sf_source / 'GeneralUser-GS.sf2'
fluidsynth = next((runtime.VAR / 'tools/fluidsynth').rglob('fluidsynth.exe'), None)
assert fluidsynth is not None, 'Run python scripts/fetch_renderer.py first'
rate = 44100


def render(midi, name):
    midi_path = base / 'midi' / (name+'.mid')
    wav_path = base / 'audio' / (name+'-drums.wav')
    midi_path.parent.mkdir(parents=True,exist_ok=True)
    wav_path.parent.mkdir(parents=True,exist_ok=True)
    midi.write(str(midi_path))
    command = [str(fluidsynth), '-ni', '-R','0','-C','0','-g','1','-r',str(rate), '-F',str(wav_path), str(soundfont),str(midi_path)]
    subprocess.run(command,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    return sf.read(wav_path,dtype='float32',always_2d=True)[0]


# Pilot measures renderer latency against an independently known note at 0.5 s.
# This is waveform-only calibration, with no transcription model predictions.
pilot = pretty_midi.PrettyMIDI()
kit = pretty_midi.Instrument(program=0,is_drum=True)
kit.notes.append(pretty_midi.Note(velocity=100,pitch=36,start=.5,end=.6))
pilot.instruments.append(kit)
pilot_audio = render(pilot,'pilot')
active = np.flatnonzero(np.max(np.abs(pilot_audio),axis=1)>1e-5)
leading_samples = int(active[0])-round(.5*rate)
if not 0 <= leading_samples <= rate//10:
    raise RuntimeError('Unexpected synthesis latency; manual investigation required')

manifest_source = json.loads((runtime.ROOT / 'evaluation/datasets/drums_only.json').read_text(encoding='utf-8'))
selected, seen = [],set()
for item in manifest_source['tracks']:
    # Full sequences >=10s, first 8 distinct performances in the frozen order.
    if item['duration_metadata'] >= 10 and item['performance'] not in seen:
        selected.append(item)
        seen.add(item['performance'])
    if len(selected)==8:
        break
assert len(selected)==8
with ZipFile(archive_path) as archive:
    non_drums = sorted(n for n in archive.namelist() if '/audio/non_drum/' in n and n.endswith('.flac'))
    mixes = [n for n in archive.namelist() if '/audio/mix/' in n and n.endswith('.flac')]
    for name in archive.namelist():
        if '/LICENSE/' in name and not name.endswith('/'):
            target = base / 'licenses' / Path(name).name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(archive.read(name))
    tracks = []
    for index,item in enumerate(selected):
        name = f"synthetic-{index+1:02d}"
        midi = pretty_midi.PrettyMIDI(str(runtime.ROOT / item['midi']))
        midi.instruments = [inst for inst in midi.instruments if inst.is_drum]
        program = (0,8,16)[index%3]
        for inst in midi.instruments:
            inst.program = program
            # FluidSynth accepts GM, while the original E-GMD MIDI is Roland.
            # Keep original MIDI, velocities and onsets; translate the render copy.
            for note in inst.notes:
                note.pitch = INSTRUMENTS[EGMD_PITCH[note.pitch]].gm
        drums = render(midi,name)[leading_samples:]
        source_name = non_drums[index % len(non_drums)]
        accompaniment_path = base / 'stems' / Path(source_name).name
        accompaniment_path.parent.mkdir(parents=True,exist_ok=True)
        accompaniment_path.write_bytes(archive.read(source_name))
        backing,sr = sf.read(accompaniment_path,dtype='float32',always_2d=True)
        if sr != rate:
            from math import gcd
            common = gcd(sr,rate)
            backing = scipy.signal.resample_poly(backing,rate//common,sr//common,axis=0)
        if backing.shape[1] == 1:
            backing = np.repeat(backing,2,axis=1)
        backing = np.tile(backing,(int(np.ceil(len(drums)/len(backing))),1))[:len(drums)]
        # Fixed source gains; common anti-clipping scaling preserves the ratio.
        mixed = drums + .5*backing
        peak = max(1.0,float(np.max(np.abs(mixed))))
        mixed = .95*mixed/peak
        audio_path = base / 'audio' / (name+'.wav')
        sf.write(audio_path,mixed,rate,subtype='FLOAT')
        # libsndfile's FLOAT WAV PEAK chunk includes wall-clock time even for identical PCM.
        # Preserve the originally frozen header timestamp so byte hashes also reproduce.
        peak_timestamp = frozen['tracks'][index]['wav_peak_timestamp'] if frozen else 0
        with audio_path.open('r+b') as wave_file:
            wave_file.seek(12)
            while True:
                chunk = wave_file.read(8)
                if len(chunk)<8:
                    raise RuntimeError('Expected WAV PEAK metadata is missing')
                size = struct.unpack('<I',chunk[4:])[0]
                if chunk[:4]==b'PEAK':
                    wave_file.seek(4,1)  # version precedes the timestamp
                    wave_file.write(struct.pack('<I',peak_timestamp))
                    break
                wave_file.seek(size+(size%2),1)
        tracks.append({'id': name, 'performance': item['performance'], 'kit': f'GeneralUser program {program}',
                       'audio': audio_path.relative_to(runtime.ROOT).as_posix(),
                       'audio_sha256': hashlib.sha256(audio_path.read_bytes()).hexdigest(),
                       'midi': item['midi'], 'reference': item['reference'],
                       'midi_sha256': item['midi_sha256'], 'reference_sha256': item['reference_sha256'],
                       'source_egmd_track': item['id'], 'accompaniment_member': source_name,
                       'accompaniment_sha256': hashlib.sha256(accompaniment_path.read_bytes()).hexdigest(),
                       'duration': len(mixed)/rate, 'common_scale': .95/peak,
                       'wav_peak_timestamp':peak_timestamp})
        print(name,item['id'],program,len(mixed)/rate,flush=True)
manifest = {'dataset':'Approved synthetic band fallback',
            'cache_set':'band_mix_fix_a', 'reference_mapping':'EGMD_PITCH',
            'render_mapping':'EGMD_PITCH -> INSTRUMENTS.gm (Roland to General MIDI)',
            'fallback_reason':f'Official STAR Drums preview contains {len(mixes)} mixes, below the required 8',
            'selection':'First 8 unique performances >=10s in frozen drums_only manifest; no predictions used',
            'source':'https://zenodo.org/records/15690078', 'star_md5':'1feacdce05f963db0e6ce1d3a5aa35fc',
            'soundfont_revision':source_revision,'soundfont_sha256':hashlib.sha256(soundfont.read_bytes()).hexdigest(),
            'renderer':'fluidsynth -ni -R 0 -C 0 -g 1 -r 44100',
            'sample_rate':rate,'leading_samples_removed':leading_samples,
            'drum_gain':1.0,'backing_gain':.5,'backing_policy':'sorted public non-drum stems round-robin; repeat if shorter; no tempo matching',
            'licenses':'GeneralUser GS License v2.0; E-GMD CC BY 4.0; STAR per-track license files in band_synthetic/licenses',
            'tracks':tracks}
if manifest_path.exists():
    old = json.loads(manifest_path.read_text(encoding='utf-8'))
    if old != manifest:
        raise RuntimeError('Reproduced synthetic assets differ from frozen manifest; refusing replacement')
else:
    manifest_path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('Frozen synthetic band',len(tracks),'pilot latency samples',leading_samples,flush=True)
