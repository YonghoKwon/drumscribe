import xml.etree.ElementTree as ET
from backend.app.notation.score import write_score, measure_errors


def test_eighth_groove_beams_two_voices_and_four_bar_systems(tmp_path):
    events=[]
    for tick in range(0,16*8,2):
        events.append({'onset':tick*.125,'instrument':'closed_hat'})
        if tick%8==0:events.append({'onset':tick*.125,'instrument':'kick'})
    path=tmp_path/'groove.musicxml'
    result=write_score(events,16.,120.,0.,path)
    root=ET.parse(path).getroot()
    assert root.findall('.//beam')
    assert {n.findtext('voice') for n in root.findall('.//note')}=={'1','2'}
    assert not root.findall('.//note[type="16th"]')
    assert [int(m.get('number')) for m in root.findall('.//measure') if m.find('print') is not None]==[5]
    assert result['events'][0]['onset']==0.
    assert not measure_errors(path)


def test_syncopated_sixteenths_and_nonkit_output_preserve_attacks(tmp_path):
    events=[{'onset':t*.125,'instrument':'snare'} for t in (0,1,3,6,7,12)]
    events.append({'onset':.5,'instrument':'claves'})
    path=tmp_path/'fill.musicxml'
    result=write_score(events,2.,120.,0.,path)
    assert result['omitted_events']==1
    assert result['omitted_by_instrument']=={'claves':1}
    assert [e['grid_tick'] for e in result['events'][:-1]]==[0,1,3,6,7,12]
    assert len(ET.parse(path).findall('.//note[unpitched]'))==6
    assert not measure_errors(path)
