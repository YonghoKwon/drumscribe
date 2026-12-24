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


PRINT_TYPES={F(4):'whole',F(2):'half',F(1):'quarter',F(1,2):'eighth',
             F(1,4):'16th',F(1,8):'32nd',F(1,16):'64th'}
HEAD_SHAPES={'0xe0cf':'slashed','0xe0a9':'x','0xe0b3':'circle-x','0xe0be':'triangle','0xe0bf':'triangle','0xe0db':'diamond'}


def _printed_pitch(note, h):
    octave,step=divmod(5*7+3-h['source_step'],7)  # top line F5
    pitch=element(note,'unpitched')
    element(pitch,'display-step','CDEFGAB'[step])
    element(pitch,'display-octave',octave)


def _printed_bar(measure, bar, divisions):
    heads=[*bar['hits'],*bar.get('tie_continuations',[])]
    for hand in bar.get('hand_directions', []):
        placement = 'above' if hand['xy'][1] < bar['staff_rect'][1] else 'below'
        direction = element(measure, 'direction', placement=placement)
        element(element(direction, 'direction-type'), 'words', hand['text'])
        element(direction, 'offset', int(F(hand['nominal']) * divisions))
        element(direction, 'voice', hand['voice'])
    for mark in bar.get('dynamics', []):
        direction = element(measure, 'direction', placement='below')
        element(element(element(direction, 'direction-type'), 'dynamics'), mark['value'])
        if bar['rhythm']:
            anchor = min(bar['rhythm'], key=lambda row: abs(row['x']-mark['x']))
            element(direction, 'offset', int(F(anchor['position'])*divisions))
    for d in bar.get('cymbal_directions',[]):
        direction=element(measure,'direction',placement='above')
        element(element(direction,'direction-type'),'words',d['text'])
        if heads:
            anchor=min(heads,key=lambda h:abs(h['source_xy'][0]-d['x']))
            element(direction,'offset',int(F(anchor['nominal_start'])*divisions))
    previous_end=0
    for voice in sorted({r.get('voice',1) for r in bar['rhythm']}):
        if previous_end:
            element(element(measure,'backup'),'duration',previous_end)
        previous_end=0
        rows=sorted((r for r in bar['rhythm'] if r.get('voice',1)==voice),key=lambda r:F(r['position']))
        for row in rows:
            start=int(F(row['position'])*divisions)
            if start>previous_end:
                element(element(measure,'forward'),'duration',start-previous_end)
            units=int(F(row['duration'])*divisions)
            previous_end=start+units
            chord=[h for h in heads if h['voice']==voice and h['group_x']==row['x'] and h['nominal_start']==row['position']] if not row.get('implicit') else []
            for h in chord:
                for g in h.get('graces',[]):
                    note=element(measure,'note')
                    element(note,'grace',slash='yes')
                    _printed_pitch(note,g)
                    element(note,'instrument',id='I_'+h['instrument'])
                    element(note,'voice',voice)
                    element(note,'type',PRINT_TYPES.get(F(g['duration_quarters']),'eighth'))
                    element(note,'stem','up' if voice==1 else 'down')
                    element(note,'notehead',HEAD_SHAPES.get(g['source_head'],'normal'))
            for i,h in enumerate(chord or [None]):
                note=element(measure,'note',**({'print-object':'no'} if row.get('implicit') else {}))
                if i:element(note,'chord')
                if h:_printed_pitch(note,h)
                else:element(note,'rest')
                element(note,'duration',units)
                if h and h.get('new_attack') is False:element(note,'tie',type='stop')
                if h and h.get('tie_start'):element(note,'tie',type='start')
                if h:element(note,'instrument',id='I_'+h['instrument'])
                element(note,'voice',voice)
                kind=PRINT_TYPES.get(F(row.get('base_duration',row['duration'])))
                if kind:element(note,'type',kind,**({'size':'cue'} if h and h.get('small_head') else {}))
                for _ in range(row.get('dots',0)):element(note,'dot')
                count=row.get('tuplet_count')
                if count:
                    tm=element(note,'time-modification')
                    element(tm,'actual-notes',count)
                    element(tm,'normal-notes',2 if count==3 else 4)
                if h:
                    element(note,'stem',('up' if voice==1 else 'down') if row['stem'] else 'none')
                    element(note,'notehead',HEAD_SHAPES.get(h['source_head'],'normal'),**({'parentheses':'yes'} if h.get('ghost') else {}))
                if h and not i:
                    for level,(x0,x1,y) in enumerate(sorted(row['beam_spans'],key=lambda p: p[2],reverse=voice==2),1):
                        x=row['stem'][0]
                        status='begin' if abs(x-x0)<1 else 'end' if abs(x-x1)<1 else 'continue'
                        element(note,'beam',status,number=str(level))
                tuplet_mark=row.get('tuplet_mark') if not i else None
                if tuplet_mark or h and (h.get('sticking') or h.get('articulations') or h.get('tremolo_slashes') or h.get('hat_marks') or h.get('accent') or h.get('new_attack') is False or h.get('tie_start')):
                    marks=element(note,'notations')
                    if tuplet_mark:element(marks,'tuplet',type=tuplet_mark)
                    if not h:continue
                    if h.get('new_attack') is False:element(marks,'tied',type='stop')
                    if h.get('tie_start'):element(marks,'tied',type='start')
                    if h.get('sticking'):
                        element(element(marks,'technical'),'other-technical',h['sticking'])
                    if h.get('hat_marks'):
                        tech=element(marks,'technical')
                        for mark in h['hat_marks']:element(tech,'stopped' if mark=='+' else 'open-string')
                    if h.get('tremolo_slashes'):
                        element(element(marks,'ornaments'),'tremolo',h['tremolo_slashes'],type='single')
                    if h.get('articulations') or h.get('accent'):
                        arts=element(marks,'articulations')
                        for label in h.get('articulations',[]):
                            element(arts,'strong-accent' if label=='^' else label)
                        if h.get('accent'):element(arts,'accent')


def write_score(score,path):
    root=ET.Element('score-partwise',version='4.0')
    info=element(element(root,'part-list'),'score-part',id='P1');element(info,'part-name','Drum kit')
    for name,spec in INSTRUMENTS.items():
        element(element(info,'score-instrument',id='I_'+name),'instrument-name',spec.label)
        midi=element(info,'midi-instrument',id='I_'+name);element(midi,'midi-channel',10);element(midi,'midi-unpitched',spec.gm+1)
    part=element(root,'part',id='P1');previous=None
    from math import lcm
    divisions=lcm(DIVISIONS,*(F(r[k]).denominator for b in score['bars'] if b.get('engraved') for r in b['rhythm'] for k in ('duration','position')))
    previous_divisions=None
    for index,bar in enumerate(score['bars']):
        measure=element(part,'measure',number=str(index+1),width='260')
        if index and index%4==0:element(measure,'print',**{'new-system':'yes'})
        n,d=map(int,bar['time_signature'].split('/'));length=F(bar.get('written_quarters') or F(n*4,d))
        active_divisions=divisions if bar.get('engraved') else DIVISIONS
        if previous!=bar['time_signature'] or active_divisions!=previous_divisions:
            previous_divisions=active_divisions
            attrs=element(measure,'attributes');element(attrs,'divisions',active_divisions)
            time=element(attrs,'time');element(time,'beats',n);element(time,'beat-type',d)
            element(element(attrs,'clef'),'sign','percussion');previous=bar['time_signature']
        if bar.get('pickup_quarters'):measure.set('implicit','yes')
        if bar.get('tempo_word'):
            direction = element(measure, 'direction')
            element(element(direction, 'direction-type'), 'words', bar['tempo_word'])
        tempo=bar.get('bpm',score['bpm'])
        if index==0 or tempo!=score['bars'][index-1].get('bpm',score['bpm']):
            direction=element(measure,'direction')
            metronome=element(element(direction,'direction-type'),'metronome');element(metronome,'beat-unit','quarter');element(metronome,'per-minute',tempo)
            sound=element(direction,'sound',tempo=str(tempo))
            if bar.get('swing_sixteenths'):
                swing=element(sound,'swing')
                element(swing,'first',2)
                element(swing,'second',1)
                element(swing,'swing-type','16th')
        if bar.get('engraved'):
            _printed_bar(measure,bar,divisions)
            continue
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
