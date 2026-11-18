import numpy as np
import cv2

from backend.app.scores.scan import staff_systems
from backend.app.scores.scan_printed import beam_count, has_long_rest
from backend.app.scores.scan_tempo import _direction_masks, tempo_directions


def test_tempo_words_above_and_below_staff_with_dashed_extender():
    staff = dict(top=120,bottom=168,space=12,x0=10,x1=400)
    ink = np.zeros((260,410),np.uint8)
    for (word,mask),(x,y) in zip(_direction_masks(),[(50,178),(90,60),(210,60)]):
        small = cv2.resize(mask,None,fx=.23,fy=.23,interpolation=cv2.INTER_AREA)
        h,w=small.shape
        ink[y:y+h,x:x+w]=(small>85)*255
        if word=='rit':
            for offset in range(3,40,9):
                ink[y+h-4:y+h-2,x+w+offset:x+w+offset+6]=255
    assert {d['word'] for d in tempo_directions(ink,[staff])}=={'rit','accel','a tempo'}


def test_short_staff_segments_survive_missing_ink_and_parallel_beam():
    ink = np.zeros((160, 1200), np.uint8)
    for y in (40, 52, 64, 76, 88):
        ink[y:y+2, 40:1140] = 255
    for x in range(83,1140,43):
        ink[40:42,x:x+3] = 0
    ink[23:29,100:740] = 255
    staffs, _ = staff_systems(ink)
    assert len(staffs)==1
    assert abs(staffs[0]['top']-40.5)<1


def test_blurred_staff_is_not_a_multimeasure_rest():
    ink = np.zeros((140,600),np.uint8)
    for y in (30,42,54,66,78):
        ink[y-2:y+3,10:580] = 255
    staff = dict(top=30,bottom=78,space=12,x0=10,x1=579)
    assert not has_long_rest(ink,[staff])
    ink[50:59,70:545] = 255
    for x in (70,544):
        ink[47:62,x-1:x+2] = 255
    assert has_long_rest(ink,[staff])


def test_staff_stroke_next_to_two_beams_does_not_shorten_sixteenth():
    ink = np.zeros((100,140),np.uint8)
    ink[20:76,35:37] = 255
    ink[20:30,35:105] = 255
    ink[35:45,35:105] = 255
    ink[50:54,:] = 255
    stem = dict(x0=12,top=20/3,bottom=25)
    assert beam_count(ink,stem,20/3,[dict(y=25)])==2

def test_block_sticking_letters_and_plain_stem():
    from backend.app.scores.scan_marks import _block_letter
    for character in ('R','L','I'):
        image = np.zeros((40,40),np.uint8)
        cv2.putText(image,character,(3,29),cv2.FONT_HERSHEY_SIMPLEX,1,255,2)
        x,y,w,h = cv2.boundingRect(image)
        assert _block_letter(image[y:y+h,x:x+w]) == (None if character=='I' else character)


def test_scan_courtesy_meter_requires_a_pair_beyond_last_bar():
    from backend.app.scores.scan import ScanPage
    page = object.__new__(ScanPage)
    page.symbols = [dict(code=0xe084,x=103,y=y) for y in (25,35)]
    staff = dict(x1=100,top=20,bottom=40,space=5)
    assert page.courtesy_meters([dict(staff,x1=59),staff]) == {(20,100):'4/4'}
    page.symbols.pop()
    assert page.courtesy_meters([staff]) == {}
