"""Outline recovery uses self-authored OFL paths, with no private score fixtures."""
import pdfplumber
from backend.app.scores.importer import read_pdf
from backend.app.scores.outline import feature,recover_page,Matcher
from scripts.round11_fixture import outline_pdf
from scripts.round11_convert import split_curves

def test_printer_path_and_filling_variants_preserve_self_authored_grid(tmp_path):
    scores=[]
    for printer in (False,True):
        path=outline_pdf(tmp_path/f'{printer}.pdf',printer=printer)
        with pdfplumber.open(path) as pdf:
            assert not pdf.pages[0].chars and not pdf.pages[0].images
        score=read_pdf(path);scores.append(score)
        assert score['bpm']==120
        assert score['time_signature']=='4/4'
        assert len(score['bars'])==4
        assert all(b['duration_valid'] for b in score['bars'])
        assert [[(h['instrument'],h['tick']) for h in b['hits']] for b in score['bars']]==[[('kick',0),('snare',4),('kick',8),('snare',12)]]*4
    assert [b['rhythm'] for b in scores[0]['bars']]==[b['rhythm'] for b in scores[1]['bars']]

def test_unknown_outline_is_retained_with_page_coordinates(tmp_path):
    score=read_pdf(outline_pdf(tmp_path/'unknown.pdf',unknown=True))
    unknown=[r for b in score['bars'] for r in b['review'] if r['reason']=='읽지 못한 윤곽 도형을 확인해 주세요']
    assert unknown and all(len(r['rect'])==4 for r in unknown)

def test_text_page_is_passed_through_unchanged():
    class Page:chars=[dict(text='x')]
    p=Page();assert recover_page(p) is p

def test_ordinary_hat_labels_change_articulation_and_persist_across_bars(tmp_path):
    score=read_pdf(outline_pdf(tmp_path/'labels.pdf',printer=True,hat_labels=True))
    assert score['bpm']==120 and len(score['bars'])==4
    assert all(b['duration_valid'] for b in score['bars'])
    assert [[h['instrument'] for h in b['hits']] for b in score['bars']]==[['open_hat']*4]*2+[['closed_hat']*4]*2
