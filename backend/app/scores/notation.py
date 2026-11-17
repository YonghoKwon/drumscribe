"""Render reviewed PDF score grids without changing the legacy writer."""
from fractions import Fraction as F
import xml.etree.ElementTree as ET
from backend.app.notation.score import element, _beams
from backend.app.notation.instruments import INSTRUMENTS

DIVISIONS=96
VALUES=[(F(4),'whole',False),(F(3),'half',True),(F(2),'half',False),(F(3,2),'quarter',True),
        (F(1),'quarter',False),(F(3,4),'eighth',True),(F(1,2),'eighth',False),
        (F(3,8),'16th',True),(F(1,4),'16th',False),(F(1,8),'32nd',False)]


def _rhythm(note, duration, voice):
    element(note,'duration',round(duration*DIVISIONS));element(note,'voice',voice)
    match=next((x for x in VALUES if x[0]==duration),None)
    if match:
        element(note,'type',match[1])
        if match[2]:element(note,'dot')
    else:
        normal=min(VALUES,key=lambda x:abs(float(x[0]-duration*F(3,2))))
        element(note,'type',normal[1])
        ratio=normal[0]/duration
        tm=element(note,'time-modification');element(tm,'actual-notes',ratio.numerator);element(tm,'normal-notes',ratio.denominator)


def write_score(score,path):
    root=ET.Element('score-partwise',version='4.0')
    info=element(element(root,'part-list'),'score-part',id='P1');element(info,'part-name','Drum kit')
    for name,spec in INSTRUMENTS.items():
        element(element(info,'score-instrument',id='I_'+name),'instrument-name',spec.label)
        midi=element(info,'midi-instrument',id='I_'+name);element(midi,'midi-channel',10);element(midi,'midi-unpitched',spec.gm+1)
    part=element(root,'part',id='P1');previous=None
    for index,bar in enumerate(score['bars']):
        measure=element(part,'measure',number=str(index+1),width='260')
        if index and index%4==0:element(measure,'print',**{'new-system':'yes'})
        n,d=map(int,bar['time_signature'].split('/'));length=F(n*4,d)
        if previous!=bar['time_signature']:
            attrs=element(measure,'attributes');element(attrs,'divisions',DIVISIONS)
            time=element(attrs,'time');element(time,'beats',n);element(time,'beat-type',d)
            element(element(attrs,'clef'),'sign','percussion');previous=bar['time_signature']
        if index==0:
            direction=element(measure,'direction')
            metronome=element(element(direction,'direction-type'),'metronome');element(metronome,'beat-unit','quarter');element(metronome,'per-minute',score['bpm'])
            element(direction,'sound',tempo=str(score['bpm']))
        for voice in (1,2):
            if voice==2:element(element(measure,'backup'),'duration',int(length*DIVISIONS))
            slots={}
            for h in bar['hits']:
                if (2 if h['instrument'] in ('kick','pedal_hat') else 1)!=voice:continue
                position=F(str(h['tick']))/4
                if 0<=position<length:slots.setdefault(position,[]).append(h)
            position=F(0);beams={}
            while position<length:
                next_position=min([x for x in slots if x>position]+[length])
                available=min(next_position-position,1-position%1)
                duration=next((v[0] for v in VALUES if v[0]<=available and (position/v[0]).denominator==1),available)
                # Preserve non-grid tuplets exactly; do not move attacks.
                if available<F(1,8) or available.denominator not in (1,2,4,8):duration=available
                hits=slots.get(position,[])
                if not hits:
                    note=element(measure,'note');element(note,'rest');_rhythm(note,duration,voice)
                for chord,h in enumerate(hits):
                    spec=INSTRUMENTS[h['instrument']]
                    if h.get('flam'):
                        grace=element(measure,'note');element(grace,'grace',slash='yes')
                        pitch=element(grace,'unpitched');element(pitch,'display-step',spec.step);element(pitch,'display-octave',spec.octave)
                        element(grace,'instrument',id='I_'+h['instrument']);element(grace,'voice',voice);element(grace,'type','eighth');element(grace,'stem','up' if voice==1 else 'down')
                    note=element(measure,'note')
                    if chord:element(note,'chord')
                    pitch=element(note,'unpitched');element(pitch,'display-step',spec.step);element(pitch,'display-octave',spec.octave)
                    _rhythm(note,duration,voice)
                    instrument=element(note,'instrument',id='I_'+h['instrument'])
                    note.remove(instrument);note.insert(list(note).index(note.find('duration'))+1,instrument)
                    element(note,'stem','up' if voice==1 else 'down')
                    element(note,'notehead',spec.head,**({'parentheses':'yes'} if h.get('ghost') else {}))
                    if h.get('accent'):element(element(element(note,'notations'),'articulations'),'accent')
                    # Tuplet duration alone does not imply a beamable glyph.
                    # E.g. a quarter-note triplet lasts 2/3 quarters, but
                    # VexFlow correctly rejects a beam on its quarter head.
                    if chord==0 and note.findtext('type') in ('eighth','16th','32nd'):
                        beams.setdefault(int(position),[]).append((note,int(position*32),int(duration*32)))
                position+=duration
            _beams(beams,unit=8)
    ET.indent(root);ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)
