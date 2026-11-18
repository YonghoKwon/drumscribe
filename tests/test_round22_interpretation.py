from backend.app.scores.interpretation import alternating_cymbal_kicks


def test_successive_kicks_require_shared_voice_and_beam():
    span = [[10, 30, 5]]
    rhythm = [dict(x=x, voice=1, beam_spans=span) for x in (10, 20)]
    hits = [dict(group_x=x, voice=1, instrument=name, source_head=shape)
            for x, name, shape in [(10, 'closed_hat', '0xe0db'), (10, 'kick', '0xe0a4'),
                                   (20, 'ride', '0xe0a9'), (20, 'kick', '0xe0a4')]]
    bar = dict(hits=hits, rhythm=rhythm)
    assert alternating_cymbal_kicks(bar)
    hits[-1]['voice'] = 2
    assert not alternating_cymbal_kicks(bar)
    hits[-1]['voice'] = 1
    rhythm[-1]['beam_spans'] = [[20, 40, 5]]
    assert not alternating_cymbal_kicks(bar)
