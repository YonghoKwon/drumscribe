from backend.app.scores.importer import events, unfold


def test_pickup_and_repeated_tempo_changes_share_one_time_axis():
    def bar(tempo, **fields):
        return dict(time_signature='3/4', bpm=tempo, hits=[{'tick': 0, 'instrument': 'kick'}], **fields)
    score = dict(bpm=120, bars=[bar(120, pickup_quarters='1'), bar(60), bar(120)])
    hits = events(score)
    assert [h['grid_tick'] for h in hits] == [0, 4, 16]
    assert [h['onset'] for h in hits] == [0, .5, 3.5]


def test_repeat_first_encountered_after_coda_jump():
    bars = [dict(segno=True), dict(to_coda=True), dict(dal_segno=True, al_coda=True),
            dict(coda=True, repeat_start=True), dict(repeat_end=True, ending=[1]), dict(ending=[2])]
    assert unfold(bars) == [0, 1, 2, 0, 1, 3, 4, 3, 5]


def test_written_ritardando_uses_only_a_slower_printed_endpoint():
    from backend.app.scores.tempo import practice_tempi
    bars = [dict(time_signature='4/4', tempo_word='rit.'),
            dict(time_signature='4/4', printed_bpm=60, tempo_word='rit.'),
            dict(time_signature='4/4', printed_bpm=190)]
    practice_tempi(bars, 120)
    assert bars[0]['practice_bpm'] == 80
    assert 'practice_bpm' not in bars[1]
