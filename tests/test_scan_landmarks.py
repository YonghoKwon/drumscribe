import numpy as np

from backend.app.scores.scan import staff_systems
from backend.app.scores.scan_printed import beam_count, has_long_rest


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
