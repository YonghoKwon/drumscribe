"""Inspect every official-train kit MIDI, excluding evaluation performances entirely."""
import csv
import hashlib
import io
from collections import Counter
from urllib.request import urlopen
from zipfile import ZipFile
from training.common import ROOT, DATA, read, write, digest
from backend.app.notation.instruments import EGMD_PITCH


def main():
    import mido
    url='https://storage.googleapis.com/magentadata/datasets/e-gmd/v1.0.0/e-gmd-v1.0.0-midi.zip'
    archive_path=DATA/'downloads/e-gmd-v1.0.0-midi.zip'
    if not archive_path.exists():
        print('Downloading official MIDI-only archive, expected103MB',flush=True)
        tmp=archive_path.with_suffix('.partial')
        with urlopen(url,timeout=120) as source,tmp.open('wb') as dest:
            while data:=source.read(1024*1024):dest.write(data)
        tmp.replace(archive_path)
    expected='5e70a6f4d760385a5e5ec986a2f02179d96f61181a920e592876b577a75844d3'
    if digest(archive_path)!=expected:raise RuntimeError('Official MIDI archive SHA256 mismatch')
    metadata=list(csv.DictReader((ROOT/'evaluation/datasets/egmd/downloads/e-gmd-v1.0.0.csv').open(encoding='utf-8')))
    excluded=set(read(ROOT/'training/manifest.json')['excluded_performances'])
    rows=[r for r in metadata if r['split']=='train' and r['id'] not in excluded]
    bad={};good=set();inspected=Counter();pitch_counts=Counter();cache={}
    with ZipFile(archive_path) as archive:
        names=archive.namelist()
        prefix=next(n[:-len(rows[0]['midi_filename'])] for n in names if n.endswith(rows[0]['midi_filename']))
        for i,row in enumerate(rows):
            payload=archive.read(prefix+row['midi_filename']);key=hashlib.sha256(payload).hexdigest()
            if key not in cache:
                midi=mido.MidiFile(file=io.BytesIO(payload))
                cache[key]=Counter(msg.note for track in midi.tracks for msg in track if msg.type=='note_on' and msg.channel==9 and msg.velocity>0)
            pitches=cache[key];pitch_counts.update(pitches)
            unknown=sorted(set(pitches)-set(EGMD_PITCH))
            if unknown:bad[row['id']]=sorted(set(bad.get(row['id'],[]))|set(unknown))
            good.add(row['id']);inspected[row['id']]+=1
            if (i+1)%5000==0:print('Audited official train MIDI',i+1,len(rows),flush=True)
    good-=set(bad)
    if any(n!=43 for n in inspected.values()):raise RuntimeError('Not all43 kit variants were checked')
    report=dict(source=url,archive_sha256=expected,archive_bytes=archive_path.stat().st_size,
                official_train_midi_files=len(rows),all43_kits_checked=True,evaluation_midi_parsed=0,
                excluded_performances=bad,eligible_documented_performances=sorted(good),pitch_counts=dict(pitch_counts),
                rule='Reject whole performance if ANY of43 kit MIDI files contains pitch outside FIX-A; never discard individual weak hits')
    write(ROOT/'training/midi-audit.json',report)
    print({k:v for k,v in report.items() if k not in ('excluded_performances','eligible_documented_performances')},flush=True)


if __name__=='__main__':main()
