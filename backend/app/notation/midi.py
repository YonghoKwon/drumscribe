"""Encode the unfolded practice score as a single GM percussion track."""
from fractions import Fraction
import json
from pathlib import Path
import struct
import xml.etree.ElementTree as ET

from .instruments import INSTRUMENTS

PPQ = 960


def variable_length(value):
    data = [value & 127]
    while value >= 128:
        value >>= 7
        data.append(128 | (value & 127))
    return bytes(reversed(data))


def score_midi(folder: Path):
    payload = json.loads((folder / 'events.json').read_text(encoding='utf-8'))
    notation = payload['notation']
    measures = ET.parse(folder / 'score.musicxml').findall('part/measure')
    bars = notation.get('bars', [])
    messages = []
    tick = Fraction(0)
    previous_meter = previous_tempo = None
    meter = (4, 4)
    bpm = notation['bpm']
    for index, measure in enumerate(measures):
        time = measure.find('attributes/time')
        if time is not None:
            meter = int(time.findtext('beats')), int(time.findtext('beat-type'))
        sound = measure.find('direction/sound[@tempo]')
        if sound is not None:
            bpm = float(sound.get('tempo'))
        bar = bars[index] if index < len(bars) else {}
        tempo = round(60_000_000 / bar.get('bpm', bpm))
        if meter != previous_meter:
            n, d = meter
            messages.append((round(tick), 0, bytes([255, 88, 4, n, d.bit_length()-1, 24, 8])))
        if tempo != previous_tempo:
            messages.append((round(tick), 0, b'\xff\x51\x03' + tempo.to_bytes(3, 'big')))
        previous_meter, previous_tempo = meter, tempo
        tick += Fraction(str(bar.get('ticks', meter[0]*16/meter[1]))) * PPQ / 4

    attacks = {}
    for hit in payload['events']:
        instrument = INSTRUMENTS.get(hit['instrument'])
        if instrument is None:
            continue  # The notation writer also omits unsupported model classes.
        position = round((hit['grid_tick'] + hit.get('subtick', 0)/2) * PPQ/4)
        velocity = max(1, min(127, round(hit.get('velocity', 80))))
        if hit.get('ghost'):
            velocity = min(40, velocity)
        elif hit.get('accent') or set(hit.get('articulations', ())) & {'accent', 'strong-accent', '^'}:
            velocity = max(110, velocity)
        attacks[position, instrument.gm] = velocity
    next_attack = {}
    for (start, pitch), velocity in sorted(attacks.items(), reverse=True):
        end = min(start + PPQ//16, next_attack.get(pitch, start + PPQ//16))
        messages.extend([(start, 2, bytes([0x99, pitch, velocity])),
                         (end, 1, bytes([0x89, pitch, 0]))])
        next_attack[pitch] = start
    track = bytearray()
    last = 0
    for at, _, data in sorted(messages):
        track.extend(variable_length(at-last) + data)
        last = at
    track.extend(variable_length(max(0, round(tick)-last)) + b'\xff\x2f\x00')
    return struct.pack('>4sIHHH4sI', b'MThd', 6, 0, 1, PPQ, b'MTrk', len(track)) + track
