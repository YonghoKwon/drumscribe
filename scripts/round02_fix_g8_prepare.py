"""Extend G8 using ONLY reference counts in the original frozen hash order."""
from collections import Counter
import csv,hashlib,json,sys
from pathlib import Path
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.instruments import EGMD_PITCH
from remote_zip import RemoteZipFile
import pretty_midi

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
base=runtime.ROOT/'evaluation/datasets/egmd'
target=runtime.ROOT/'evaluation/datasets/drums_only_g8.json'
if target.exists():raise SystemExit('Frozen G8 manifest exists; reselection refused')
original=read(runtime.ROOT/'evaluation/datasets/drums_only.json')
tracks=list(original['tracks'])
counts=Counter(e['instrument'] for t in tracks for e in read(runtime.ROOT/t['reference']))
rows=list(csv.DictReader((base/'downloads/e-gmd-v1.0.0.csv').open(encoding='utf-8')))
existing={t['audio'] for t in tracks}
rows=[r for r in rows if r['split']=='test' and r['time_signature']=='4-4' and r['kit_name'] in original['kits']
      and 'evaluation/datasets/egmd/audio/'+r['audio_filename'] not in existing]
rows.sort(key=lambda r:hashlib.sha256(('ROUND-01:'+r['audio_filename']).encode()).hexdigest())
labels=('high_tom','mid_tom','floor_tom')
with ZipFile(RemoteZipFile('https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0.zip')) as archive:
    for row in rows:
        if all(counts[k]>=30 for k in labels):break
        midi=base/'midi'/row['midi_filename'];midi.parent.mkdir(parents=True,exist_ok=True)
        if not midi.exists():midi.write_bytes(archive.read('e-gmd-v1.0.0/'+row['midi_filename']))
        music=pretty_midi.PrettyMIDI(str(midi))
        # Preserve unmapped non-tom notes explicitly; never drop a reference or
        # guess its family to make sample coverage or accuracy look better.
        refs=[{'onset':float(n.start),'instrument':EGMD_PITCH.get(n.pitch,f'unknown_egmd_{n.pitch}'),'egmd_pitch':n.pitch,'velocity':n.velocity}
              for inst in music.instruments if inst.is_drum for n in inst.notes]
        added=Counter(e['instrument'] for e in refs)
        if not any(counts[k]<30 and added[k]>0 for k in labels):continue
        audio=base/'audio'/row['audio_filename'];audio.parent.mkdir(parents=True,exist_ok=True)
        if not audio.exists():audio.write_bytes(archive.read('e-gmd-v1.0.0/'+row['audio_filename']))
        stem=str(Path(row['audio_filename']).with_suffix('')).replace('\\','__').replace('/','__')
        reference=base/'references_g8'/(stem+'.json');reference.parent.mkdir(parents=True,exist_ok=True)
        reference.write_text(json.dumps(refs,indent=2)+'\n',encoding='utf-8')
        tracks.append({'id':stem,'performance':row['id'],'kit':row['kit_name'],'split':row['split'],
                       'bpm':int(row['bpm']),'duration_metadata':float(row['duration']),
                       **{k:p.relative_to(runtime.ROOT).as_posix() for k,p in [('audio',audio),('midi',midi),('reference',reference)]},
                       **{k+'_sha256':sha(p) for k,p in [('audio',audio),('midi',midi),('reference',reference)]}})
        counts.update(added)
        print('G8 REFERENCE-ONLY ADD',stem,{k:counts[k] for k in labels},flush=True)
manifest={**original,'cache_set':'drums_only_g8','tracks':tracks,
          'g8_reference_counts':{k:counts[k] for k in labels},
          'extension_policy':'Original20 unchanged; same ROUND-01:audio_filename SHA256 order, same test4/4 and five kits; add only when MIDI contributes to tom class below30; stop once every tom has30. No model predictions used.'}
target.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
print('FROZEN',len(tracks),'tracks',manifest['g8_reference_counts'])
