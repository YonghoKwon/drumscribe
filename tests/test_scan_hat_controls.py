import cv2
import numpy as np

from backend.app.scores.importer import _cross_bar_ties
from backend.app.scores.scan_printed import hat_controls


def test_isolated_marks_keep_their_head_and_ignore_letters():
    ink = np.zeros((220, 300), np.uint8)
    staff = dict(space=20, top=160, bottom=240, x0=0, x1=300)
    heads = []
    for x in (50, 130, 220):
        heads.append(dict(x=(x-10)/3, y=150/3, width=20/3, code=0xE0A9))
    cv2.circle(ink,(50,50),8,255,2)
    cv2.line(ink,(120,50),(140,50),255,3)
    cv2.line(ink,(130,40),(130,60),255,3)
    cv2.circle(ink,(220,50),8,255,2)
    cv2.line(ink,(232,40),(232,58),255,2)
    marks = hat_controls(ink,[staff],heads)
    assert {(m['code'],tuple(m['hat_owner'])) for m in marks} == {
        (0xE5E7,(heads[0]['x'],heads[0]['y'])),
        (0xE5E5,(heads[1]['x'],heads[1]['y']))}


def test_scan_tie_to_plus_keeps_a_closure_without_an_extra_attack():
    start = dict(tick=12,nominal_start='3',duration_quarters='1',instrument='open_hat',
                 source_head='0xe0a9',source_xy=[10,20],source_step=-1,voice=1)
    end = dict(start,tick=0,nominal_start='0',instrument='closed_hat',hat_marks=['+'],
               source_xy=[22,20])
    prev = dict(time_signature='4/4',hits=[start])
    bar = dict(staff_rect=[20,22,50,42],hits=[end],scan_geometry=True,
               tie_shapes=[dict(rect=[15,17,22,19])],review=[])
    _cross_bar_ties([prev,bar])
    assert start['tie_start'] and not bar['hits']
    continuation, = bar['tie_continuations']
    assert continuation['action']=='close_hat' and not continuation['new_attack']
