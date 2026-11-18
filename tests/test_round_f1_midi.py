from io import BytesIO
import json
import mido
from backend.app.notation.midi import score_midi


def test_pickup_tempo_meter_and_dynamics(tmp_path):
    (tmp_path/'score.musicxml').write_text(
        '<score-partwise><part><measure><attributes><time><beats>4</beats><beat-type>4</beat-type>'
        '</time></attributes></measure><measure><attributes><time><beats>6</beats><beat-type>8</beat-type>'
        '</time></attributes></measure></part></score-partwise>', encoding='utf8')
    hits = [dict(instrument='snare', grid_tick=t, **mark) for t,mark in
            [(0, {'ghost':True}), (4, {}), (4, {'accent':True,'subtick':1})]]
    payload = dict(notation=dict(bpm=120, bars=[dict(ticks=4,bpm=120),dict(ticks=12,bpm=90)]), events=hits)
    (tmp_path/'events.json').write_text(json.dumps(payload), encoding='utf8')
    midi = mido.MidiFile(file=BytesIO(score_midi(tmp_path)))
    t = 0
    notes, tempi, meters = [], [], []
    for msg in midi.tracks[0]:
        t += msg.time
        if msg.type == 'note_on':
            assert msg.channel == 9 and msg.note == 38
            notes.append((t,msg.velocity))
        elif msg.type == 'set_tempo':
            tempi.append((t,msg.tempo))
        elif msg.type == 'time_signature':
            meters.append((t,msg.numerator,msg.denominator))
    assert midi.ticks_per_beat == 960
    assert [t for t,_ in notes] == [0,960,1080]
    assert notes[0][1] < notes[1][1] < notes[2][1]
    assert tempi == [(0,500000),(960,666667)]
    assert meters == [(0,4,4),(960,6,8)]
    assert t == 3840
