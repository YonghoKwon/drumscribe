"""Independent authored geometry verifies timing, not private score answers."""
from backend.app.scores.importer import read_pdf
from backend.app.scores.outline import feature
from backend.app.scores.outline_printer import is_beam,separate_stem
from scripts.round11b_fixture import printer_score


def test_full_system_two_voices_are_concurrent(tmp_path):
    score=read_pdf(printer_score(tmp_path/'voices.pdf'))
    assert len(score['bars'])==4
    for b in score['bars']:
        assert b['voice_durations']=={'1':'4','2':'4'}
        assert b['duration_valid']
        assert [h['tick'] for h in b['hits'] if h['instrument']=='kick']==[0,4,8,12]
        assert [h['tick'] for h in b['hits'] if h['instrument']=='closed_hat']==list(range(0,16,2))


def test_h_rest_count_expands_without_creating_attacks(tmp_path):
    score=read_pdf(printer_score(tmp_path/'rest.pdf',collapsed=True))
    assert len(score['bars'])==6
    assert all(b['duration_valid'] and not b['hits'] for b in score['bars'][:3])
    assert [b['multi_rest_index'] for b in score['bars'][:3]]==[1,2,3]
    assert all(b['duration_valid'] for b in score['bars'][3:])


def test_sloped_beam_uses_thickness_not_bounding_height():
    path=[('m',(0,0)),('l',(20,4)),('l',(20,6.5)),('l',(0,2.5)),('h',)]
    stems=[dict(x0=0,width=0,height=20,top=1,bottom=21)]
    assert is_beam(path,stems,5)
    assert not is_beam(path,[],5)


def test_attached_stem_is_split_at_the_curved_head_band():
    path=[('m',(6,0)),('c',(6,1.4),(3,3),(1,3)),('c',(-1,3),(0,0),(3,-1)),
          ('c',(4,-1),(5,-1),(5.6,-.5)),('l',(5.6,-16)),('l',(6,-16)),('l',(6,0)),('h',)]
    head,stem=separate_stem(path,5)
    assert stem and stem['top']==-16 and stem['height']>15
    assert feature(head)['span'][1]<=4.01
    assert feature(path)['span'][1]>18


def test_ride_direction_persists_until_closed_hat_label(tmp_path):
    score=read_pdf(printer_score(tmp_path/'legend.pdf',legends=True))
    assert all(b['duration_valid'] for b in score['bars'])
    cymbals=[[h['instrument'] for h in b['hits'] if h['source_head']=='0xe0a9'] for b in score['bars']]
    assert cymbals==[['ride']*8]*2+[['closed_hat']*8]*2
