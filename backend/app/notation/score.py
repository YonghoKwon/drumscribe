"""4/4 sixteenth grid; direct MusicXML fallback for percussion instrument definitions."""
import math
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET
from backend.app.notation.instruments import INSTRUMENTS


def quantize(events, duration, bpm, first_beat):
    if not math.isfinite(bpm) or not 20 <= bpm <= 400:
        raise ValueError('BPM must be finite and between 20 and 400')
    if not math.isfinite(first_beat) or not 0 <= first_beat <= duration:
        raise ValueError('First beat must be inside the audio duration')
    ticks = [math.floor((x['onset']-first_beat)*bpm/60*4+.5) for x in events]
    origin = min(0,min(ticks,default=0)//16*16)
    quantized = [{**event,'grid_tick':tick-origin} for event,tick in zip(events,ticks)]
    end = max(math.ceil((duration-first_beat)*bpm/60*4)-origin,max(ticks,default=0)-origin+1,1)
    return quantized,max(1,math.ceil(end/16)),origin


def element(parent, tag, value=None, **attributes):
    item = ET.SubElement(parent,tag,attributes)
    if value is not None:
        item.text = str(value)
    return item


def _durations(ticks, start=0, unit=1):
    while ticks:
        span = next(x for x in (32,16,8,4,2,1)[2-unit:] if x<=ticks and start%x==0)
        yield span
        ticks -= span
        start += span


TYPES = {16:'whole',8:'half',4:'quarter',3:'eighth',2:'eighth',1:'16th'}


# Same table in 32nd units, used when a score contains `subtick` events.
TYPES_32 = {32:'whole',16:'half',8:'quarter',6:'eighth',4:'eighth',3:'16th',2:'16th',1:'32nd'}


def _subtick(event):
    value = event.get('subtick') or 0
    if value not in (0,1):
        raise ValueError('subtick must be 0 or 1')
    return int(value)


def _type(note, span, unit):
    """Write <type> (+<dot>) for a span counted in 16ths (unit 1) or 32nds (unit 2)."""
    if unit == 1:
        element(note,'type',TYPES[span])
        dotted = span == 3
    else:
        element(note,'type',TYPES_32[span])
        dotted = span in (3,6)
    if dotted:
        element(note,'dot')


def _rhythm(note, span, voice, unit=1):
    element(note,'duration',span)
    element(note,'voice',voice)
    _type(note,span,unit)


def _note_span(available, position, unit):
    """Longest single note value that fits; any remainder is written as rests."""
    if unit == 1:
        return available
    if position % 2:
        return 1
    return max(x for x in (8,6,4,3,2,1) if x<=available)


def _beams(groups, unit=1):
    """Beam adjacent attacks within a quarter beat, with proper 16th/32nd hooks."""
    def level(span):
        k = span*2//unit
        return 1 if k>=4 else 2 if k>=2 else 3
    def add(note,value,number):
        beam=element(note,'beam',value,number=number)
        notations=note.find('notations')
        if notations is not None:
            note.remove(beam)
            note.insert(list(note).index(notations),beam)
    for members in groups.values():
        if len(members) < 2:
            continue
        for i,(note,tick,span) in enumerate(members):
            add(note,'begin' if i==0 else 'end' if i==len(members)-1 else 'continue','1')
            for number in range(2,level(span)+1):
                prev = i>0 and level(members[i-1][2])>=number
                after = i+1<len(members) and level(members[i+1][2])>=number
                value = 'continue' if prev and after else 'end' if prev else 'begin' if after else 'backward hook' if i else 'forward hook'
                add(note,value,str(number))


def write_score(events, duration, bpm, first_beat, path):
    quantized,measures,origin = quantize(events,duration,bpm,first_beat)
    supported = [x for x in quantized if x['instrument'] in INSTRUMENTS]
    omitted = len(events)-len(supported)
    omitted_by_instrument = dict(Counter(e['instrument'] for e in events if e['instrument'] not in INSTRUMENTS))
    # 32nd notes exist only when an event asks for one; otherwise the 16th grid
    # (divisions 4) is written exactly as before.
    unit = 2 if any(_subtick(x) for x in supported) else 1
    bar,quarter = 16*unit,4*unit
    merged = len(supported)-len({(x['grid_tick'],_subtick(x),x['instrument']) for x in supported})
    root = ET.Element('score-partwise',version='4.0')
    element(element(root,'work'),'work-title','Drum transcription')
    element(element(root,'identification'),'creator','drumscribe',type='composer')
    defaults = element(root,'defaults')
    scaling = element(defaults,'scaling')
    element(scaling,'millimeters',7)
    element(scaling,'tenths',40)
    layout = element(defaults,'page-layout')
    element(layout,'page-height',1697)
    element(layout,'page-width',1200)
    margins = element(layout,'page-margins',type='both')
    for name in ('left-margin','right-margin','top-margin','bottom-margin'):
        element(margins,name,50)
    part_info = element(element(root,'part-list'),'score-part',id='P1')
    element(part_info,'part-name','Drum kit')
    for name,spec in INSTRUMENTS.items():
        element(element(part_info,'score-instrument',id='I_'+name),'instrument-name',spec.label)
    for name,spec in INSTRUMENTS.items():
        midi = element(part_info,'midi-instrument',id='I_'+name)
        element(midi,'midi-channel',10)
        element(midi,'midi-program',1)
        element(midi,'midi-unpitched',spec.gm+1)
    part = element(root,'part',id='P1')
    legend = [
        'Kick F4; Snare C5; Side stick C5 x; Closed HH G5 x; Open HH G5 o',
        'Pedal HH D4 x; 스몰 탐 E5; 미들 탐 D5; 플로어 탐 A4',
        'Crash A5 x; Ride F5 x; China B5 x; Splash C6 x; Ride bell unsupported',
        f'4/4; 1/16 grid; first downbeat {first_beat:.3f}s; omitted {omitted}; merged {merged}',
    ]
    by_measure = {}
    for event in supported:
        by_measure.setdefault(event['grid_tick']//16,[]).append(event)
    for index in range(measures):
        measure = element(part,'measure',number=str(index+1),width='260')
        if index and index % 4 == 0:
            element(measure,'print',**{'new-system':'yes'})
        if index == 0:
            attrs = element(measure,'attributes')
            element(attrs,'divisions',quarter)
            time = element(attrs,'time')
            element(time,'beats',4)
            element(time,'beat-type',4)
            element(element(attrs,'clef'),'sign','percussion')
            # OSMD concatenates separate words at one beat; one multiline label wraps correctly.
            direction = element(measure,'direction',placement='above')
            element(element(direction,'direction-type'),'words','\n'.join(legend),
                    **{'font-size':'8','{http://www.w3.org/XML/1998/namespace}space':'preserve'})
            direction = element(measure,'direction',placement='above')
            metronome = element(element(direction,'direction-type'),'metronome')
            element(metronome,'beat-unit','quarter')
            element(metronome,'per-minute',f'{bpm:.6f}')
            element(direction,'sound',tempo=f'{bpm:.6f}')
        slots = {1:{},2:{}}
        for event in by_measure.get(index,[]):
            voice = 2 if event['instrument'] in ('kick','pedal_hat') else 1
            slots[voice].setdefault(event['grid_tick']%16*unit+_subtick(event),{})[event['instrument']] = event
        for voice in (1,2):
            if voice == 2:
                element(element(measure,'backup'),'duration',bar)
            tick = 0
            beam_groups = {}
            while tick < bar:
                if tick not in slots[voice]:
                    end = next((x for x in range(tick+1,bar) if x in slots[voice]),bar)
                    for span in _durations(end-tick,tick,unit):
                        n = element(measure,'note')
                        element(n,'rest')
                        _rhythm(n,span,voice,unit)
                        tick += span
                    continue
                next_attack = next((t for t in range(tick+1,bar) if t in slots[voice]),bar)
                end = min(next_attack, (tick//quarter+1)*quarter)
                span = _note_span(end-tick,tick,unit)
                # Flam: one slashed grace note per flagged instrument, before the main note.
                flams = [name for name,event in slots[voice][tick].items() if event.get('flam')]
                for grace_index,name in enumerate(flams):
                    spec = INSTRUMENTS[name]
                    n = element(measure,'note')
                    element(n,'grace',slash='yes')
                    if grace_index:
                        element(n,'chord')
                    pitch = element(n,'unpitched')
                    element(pitch,'display-step',spec.step)
                    element(pitch,'display-octave',spec.octave)
                    element(n,'instrument',id='I_'+name)
                    element(n,'voice',voice)
                    element(n,'type','eighth')
                    element(n,'stem','up' if voice==1 else 'down')
                    element(n,'notehead',spec.head)
                for chord_index,(name,event) in enumerate(slots[voice][tick].items()):
                    spec = INSTRUMENTS[name]
                    n = element(measure,'note')
                    if chord_index:
                        element(n,'chord')
                    pitch = element(n,'unpitched')
                    element(pitch,'display-step',spec.step)
                    element(pitch,'display-octave',spec.octave)
                    # Percussion duration expresses the readable rhythmic cell;
                    # the original onset and quantized attack remain unchanged.
                    element(n,'duration',span)
                    element(n,'instrument',id='I_'+name)
                    element(n,'voice',voice)
                    _type(n,span,unit)
                    element(n,'stem','up' if voice==1 else 'down')
                    if event.get('ghost'):
                        element(n,'notehead',spec.head,parentheses='yes')
                    else:
                        element(n,'notehead',spec.head)
                    if name == 'open_hat' or event.get('accent'):
                        notations = element(n,'notations')
                        if name == 'open_hat':
                            element(element(notations,'technical'),'open-string')
                        if event.get('accent'):
                            element(element(notations,'articulations'),'accent')
                    if chord_index == 0 and span < quarter:
                        beam_groups.setdefault(tick//quarter,[]).append((n,tick,span))
                tick += span
            _beams(beam_groups,unit)
        if index == measures-1:
            element(element(measure,'barline',location='right'),'bar-style','light-heavy')
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    ET.indent(root)
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
    errors = measure_errors(path)
    if errors:
        raise ValueError(f'MusicXML duration validation failed: {errors[:3]}')
    return {'bpm':bpm,'first_beat':first_beat,'grid':16,'time_signature':'4/4',
            'lead_in_origin_tick':origin,'measure_count':measures,'omitted_events':omitted,
            'omitted_by_instrument':omitted_by_instrument,
            'merged_events':merged,'events':quantized,'writer':'xml.etree',
            'layout':{'voices':2,'measures_per_system':4,'beam_unit':'quarter beat'}}


def measure_errors(path):
    root = ET.parse(path).getroot()
    errors = []
    for part in root.findall('part'):
        divisions = None
        for measure in part.findall('measure'):
            div = measure.findtext('attributes/divisions')
            divisions = int(div) if div else divisions
            totals = {}
            for n in measure.findall('note'):
                if n.find('chord') is not None or n.find('grace') is not None:
                    continue
                voice = n.findtext('voice','1')
                totals[voice] = totals.get(voice,0)+int(n.findtext('duration','0'))
            if not totals or not divisions:
                errors.append((measure.get('number'),'missing durations'))
            elif any(value != 4*divisions for value in totals.values()):
                errors.append((measure.get('number'),totals,4*divisions))
    return errors
