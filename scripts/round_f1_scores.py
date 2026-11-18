"""Check exported MIDI independently against the unfolded imported bars and transcription XML."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import mido
from backend.app.jobs import service as jobs
from backend.app.notation.instruments import INSTRUMENTS
from backend.app.scores import service as scores
from backend.app.scores.importer import read_pdf


def digest(folder):
    return {p: hashlib.sha256((folder/p).read_bytes()).hexdigest()
            for p in ('events.json', 'score.musicxml')}


def check(folder, notes, tempi, meters):
    from backend.app.notation.midi import score_midi
    midi = mido.MidiFile(file=BytesIO(score_midi(folder)))
    assert midi.type == 0
    actual = []
    tempo = []
    meter = []
    tick = 0
    for msg in midi.tracks[0]:
        tick += msg.time
        at = Fraction(tick, midi.ticks_per_beat)
        if msg.type == 'note_on':
            assert msg.channel == 9 and msg.velocity > 0
            actual.append((at, msg.note))
        elif msg.type == 'set_tempo':
            tempo.append((at, msg.tempo))
        elif msg.type == 'time_signature':
            meter.append((at, f'{msg.numerator}/{msg.denominator}'))
    assert Counter(actual) == Counter(notes), (len(actual), len(notes), (Counter(notes)-Counter(actual)).most_common(4))
    assert tempo == tempi and meter == meters, (tempo, tempi, meter, meters)
    return dict(notes=len(actual), tempi=len(tempo), meters=len(meter))


def pdf_expected(data):
    notes, tempi, meters = [], [], []
    at = Fraction(0)
    for bar in data['bars']:
        sig = bar['time_signature']
        if not meters or sig != meters[-1][1]:
            meters.append((at, sig))
        bpm = bar.get('practice_bpm', bar.get('bpm', data['bpm']))
        tempo = round(60000000/bpm)
        if not tempi or tempo != tempi[-1][1]:
            tempi.append((at, tempo))
        for hit in bar['hits']:
            offset = Fraction(hit['played_start']) if 'played_start' in hit else Fraction(hit['tick'])/4
            notes.append((at+offset, INSTRUMENTS[hit['instrument']].gm))
        n,d = map(int,sig.split('/'))
        at += Fraction(bar.get('pickup_quarters', Fraction(4*n,d)))
    return notes, tempi, meters


def transcription_expected(folder):
    root = ET.parse(folder/'score.musicxml')
    bpm = json.loads((folder/'state.json').read_text(encoding='utf8'))['bpm']
    notes = []
    for index, measure in enumerate(root.findall('part/measure')):
        at = Fraction(index*4)
        for el in measure:
            if el.tag == 'attributes':
                div = int(el.findtext('divisions'))
            duration = Fraction(int(el.findtext('duration', '0')), div)
            if el.tag == 'backup':
                at -= duration
            elif el.tag == 'forward':
                at += duration
            elif el.tag == 'note' and el.find('grace') is None:
                if el.find('chord') is None:
                    onset = at
                    at += duration
                if (instrument := el.find('instrument')) is not None:
                    notes.append((onset, INSTRUMENTS[instrument.get('id')[2:]].gm))
    return notes, [(0, round(60000000/bpm))], [(0, '4/4')]


def main():
    p=argparse.ArgumentParser()
    p.add_argument('assets',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('--baseline',action='store_true')
    args=p.parse_args()
    dest=args.dest.resolve()
    from backend.app import runtime
    assert dest.is_relative_to(runtime.VAR)
    dest.mkdir(parents=True,exist_ok=True)
    jobs.JOBS=dest/'jobs'
    jobs.JOBS.mkdir(exist_ok=True)
    scores.SCORES=dest/'scores'
    rows=[]
    files=sorted((args.assets/'real/talkfile').glob('*.pdf'))+[args.assets/'real/ms3-holdout/chukbae3.pdf']
    assert len(files)==4
    for path in files:
        sid,_=scores.create(path.name)
        data=read_pdf(path,scores.folder(sid),retain_notation=True)
        scores.snapshot(sid,data,'import')
        jobs.release(sid)
        state=scores.confirm(sid,1)
        folder=jobs.folder(state['practice_job_id'])
        row=dict(title=path.name,score=sid,job=folder.name,hashes=digest(folder))
        if not args.baseline:
            row.update(check(folder,*pdf_expected(data)))
        rows.append(row)
        print(row,flush=True)
    source=args.assets/'jobs/1daa06e177934b20846f70270ebf8896'
    folder=jobs.JOBS/source.name
    folder.mkdir(exist_ok=True,parents=True)
    for name in ('raw.json','state.json'):
        shutil.copyfile(source/name,folder/name)
    state=jobs.read(folder.name)
    jobs.notation(folder.name,state['bpm'],state['first_beat'])
    row=dict(title='transcription',job=folder.name,hashes=digest(folder))
    if not args.baseline:
        row.update(check(folder,*transcription_expected(folder)))
    rows.append(row)
    print(row,flush=True)
    (dest/'report.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
