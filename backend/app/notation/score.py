"""4/4, sixteenth-note grid. Originals remain unchanged in returned events."""
import math
from pathlib import Path
import xml.etree.ElementTree as ET
from backend.app.notation.instruments import INSTRUMENTS


def quantize(events, duration, bpm, first_beat):
    if not math.isfinite(bpm) or not 20 <= bpm <= 400:
        raise ValueError('BPM must be finite and between 20 and 400')
    if not math.isfinite(first_beat) or not 0 <= first_beat <= duration:
        raise ValueError('First beat must be inside the audio duration')
    ticks = [math.floor((x['onset']-first_beat)*bpm/60*4 + .5) for x in events]
    # Retain pre-downbeat events as complete padded lead-in measures.
    origin = min(0, min(ticks, default=0)//16*16)
    quantized = [{**event, 'grid_tick': tick-origin} for event,tick in zip(events,ticks)]
    end_tick = max(math.ceil((duration-first_beat)*bpm/60*4)-origin, max(ticks,default=0)-origin+1, 1)
    return quantized, max(1, math.ceil(end_tick/16)), origin


def _durations(ticks):
    while ticks:
        part = next(x for x in (16,8,4,2,1) if x <= ticks)
        yield part
        ticks -= part


def write_score(events, duration, bpm, first_beat, path):
    from music21 import clef, duration as m_duration, expressions, instrument, meter, metadata, note, percussion, stream, tempo
    quantized, measures, origin = quantize(events, duration, bpm, first_beat)
    score = stream.Score()
    score.metadata = metadata.Metadata(title='Drum transcription', composer='drumscribe')
    part = stream.Part(id='Drums')
    part.partName = 'Drum kit'
    kit = instrument.Percussion()
    part.insert(0, kit)
    omitted = sum(x['instrument'] not in INSTRUMENTS for x in events)
    legend = [
        'Kick F4; Snare C5; Side stick C5 x; Closed HH G5 x; Open HH G5 o',
        'Pedal HH D4 x; High tom E5; Mid tom D5; Floor tom A4',
        'Crash A5 x; Ride F5 x; China B5 x; Splash C6 x; Ride bell unsupported',
        f'4/4, 1/16 grid. First downbeat {first_beat:.3f}s. Omitted percussion: {omitted}',
    ]
    for index in range(measures):
        measure = stream.Measure(number=index+1)
        if index == 0:
            measure.insert(0, clef.PercussionClef())
            measure.insert(0, meter.TimeSignature('4/4'))
            measure.insert(0, tempo.MetronomeMark(number=bpm))
            for text in legend:
                expression = expressions.TextExpression(text)
                expression.style.fontSize = 8
                measure.insert(0, expression)
        slots = {1: {}, 2: {}}
        for event in quantized:
            tick = event['grid_tick']
            if tick//16 == index and event['instrument'] in INSTRUMENTS:
                voice = 2 if event['instrument'] in ('kick','pedal_hat') else 1
                slots[voice].setdefault(tick%16, {})[event['instrument']] = event
        for voice_id in (1,2):
            voice = stream.Voice(id=voice_id)
            tick = 0
            while tick < 16:
                if tick in slots[voice_id]:
                    notes = []
                    for name,event in slots[voice_id][tick].items():
                        spec = INSTRUMENTS[name]
                        n = note.Unpitched()
                        n.displayStep, n.displayOctave = spec.step, spec.octave
                        n.notehead = spec.head
                        n.stemDirection = 'down' if voice_id == 2 else 'up'
                        inst = instrument.UnpitchedPercussion()
                        inst.instrumentName = spec.label
                        inst.percMapPitch = spec.gm
                        n.storedInstrument = inst
                        n.volume.velocity = max(1,min(127,event['velocity']))
                        if name == 'open_hat':
                            n.expressions.append(expressions.TextExpression('o'))
                        notes.append(n)
                    value = notes[0] if len(notes)==1 else percussion.PercussionChord(notes)
                    value.duration = m_duration.Duration(.25)
                    voice.insert(tick/4, value)
                    tick += 1
                else:
                    end = next((x for x in range(tick+1,16) if x in slots[voice_id]),16)
                    for span in _durations(end-tick):
                        rest = note.Rest(quarterLength=span/4)
                        voice.insert(tick/4, rest)
                        tick += span
            measure.insert(0,voice)
        part.append(measure)
    score.insert(0,part)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    score.write('musicxml', fp=str(path))
    errors = measure_errors(path)
    if errors:
        raise ValueError(f'MusicXML measure duration validation failed: {errors[:3]}')
    return {'bpm': bpm, 'first_beat': first_beat, 'grid': 16, 'time_signature': '4/4',
            'lead_in_origin_tick': origin, 'measure_count': measures, 'omitted_events': omitted,
            'events': quantized}


def measure_errors(path):
    """Count every voice in every measure, including rests; ignore chord duplicates."""
    root = ET.parse(path).getroot()
    errors, divisions = [], None
    for part in root.findall('part'):
        for measure in part.findall('measure'):
            div = measure.findtext('attributes/divisions')
            divisions = int(div) if div else divisions
            totals = {}
            for n in measure.findall('note'):
                if n.find('chord') is not None or n.find('grace') is not None:
                    continue
                voice = n.findtext('voice','1')
                totals[voice] = totals.get(voice,0) + int(n.findtext('duration','0'))
            if not totals or not divisions:
                errors.append((measure.get('number'),'missing durations'))
            elif any(value != 4*divisions for value in totals.values()):
                errors.append((measure.get('number'),totals,4*divisions))
    return errors
