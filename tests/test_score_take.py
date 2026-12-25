"""ROUND-B1 S1 and C4: scores and performances synthesised here."""
import numpy as np
import pytest

from backend.app.practice import score_take, tempo
from scripts.round_b1_eval import SR, kit

SOUND = {'closed_hat': 'hat'}


def make(seed=3, meters=None, bpms=None, intro_hats=0):
    """A written drum part whose bars differ, so a section of it can be told apart."""
    rng = np.random.default_rng(seed)
    meters = meters or [16] * 24
    bpms = bpms or [100] * len(meters)
    events, bars, tick = [], [], 0
    for number, (ticks, bpm) in enumerate(zip(meters, bpms)):
        bars.append({'ticks': ticks, 'bpm': bpm})
        if number < intro_hats:  # written bars of hi-hat quarters only
            events += [{'grid_tick': tick + t, 'instrument': 'closed_hat'} for t in range(0, ticks, 4)]
        else:
            events += [{'grid_tick': tick + t, 'instrument': 'closed_hat'} for t in range(0, ticks, 2)]
            kicks = {0, *rng.choice(np.arange(2, ticks, 2), 2, replace=False).tolist()}
            free = [t for t in range(2, ticks, 2) if t not in kicks]
            events += [{'grid_tick': tick + int(t), 'instrument': 'kick'} for t in kicks]
            events += [{'grid_tick': tick + int(t), 'instrument': 'snare'} for t in rng.choice(free, 2, replace=False)]
        tick += ticks
    return {'events': events, 'notation': {'bpm': bpms[0], 'bars': bars, 'measure_count': len(bars)}}


def perform(score, first=1, last=None, lead=1.0, seed=1, extra=(), drop=()):
    rng = np.random.default_rng(seed)
    bars = score['notation']['bars']
    last = last or len(bars)
    starts = np.concatenate(([0], np.cumsum([b['ticks'] for b in bars])))
    seconds = np.concatenate(([0], np.cumsum([b['ticks'] * 15 / b['bpm'] for b in bars])))
    hits = list(extra)
    for event in score['events']:
        tick = event['grid_tick']
        bar = int(np.searchsorted(starts, tick, side='right'))
        if first <= bar <= last and bar not in drop:
            at = np.interp(tick, starts, seconds) - seconds[first - 1] + lead + .006 * rng.standard_normal()
            hits.append((at, SOUND.get(event['instrument'], event['instrument'])))
    return kit(sorted(hits))


def run(score, audio, **options):
    return score_take.analyze(audio, SR, tempo.detect(audio, SR), score, title='연습곡', **options)


PLAIN = [16] * 24
METERS = [16] * 8 + [12] * 8 + [16] * 8
TEMPOS = [100] * 12 + [112] * 12
CASES = {
    'whole-a': (dict(seed=3), 1, 24), 'whole-b': (dict(seed=4), 1, 24),
    'mid-start-a': (dict(seed=3), 9, 24), 'mid-start-b': (dict(seed=5), 14, 24),
    'mid-end-a': (dict(seed=3), 1, 13), 'mid-end-b': (dict(seed=6), 5, 17),
    'meter-a': (dict(seed=3, meters=METERS), 1, 24), 'meter-b': (dict(seed=8, meters=METERS), 7, 19),
    'tempo-a': (dict(seed=3, bpms=TEMPOS), 1, 24), 'tempo-b': (dict(seed=9, bpms=TEMPOS), 7, 20),
}


@pytest.mark.parametrize('name', CASES)
def test_bar_numbers_are_right(name):
    options, first, last = CASES[name]
    score = make(**options)
    result = run(score, perform(score, first, last))
    section = result['score']
    assert section['state'] == 'aligned'
    assert (section['first_bar'], section['last_bar']) == (first, last)
    assert [b['bar'] for b in section['bars']] == list(range(first, last + 1))
    # Each bar line lands where that bar was really played.
    bars = score['notation']['bars']
    seconds = np.concatenate(([0], np.cumsum([b['ticks'] * 15 / b['bpm'] for b in bars])))
    for row in section['bars']:
        assert row['time'] == pytest.approx(1.0 + seconds[row['bar'] - 1] - seconds[first - 1], abs=.08)
    assert section['missing'] == [] and section['extra'] == []
    if name.startswith('tempo'):
        assert result['keep']['key'] == 'good' and result['spots'] == []
        assert {row['reference'] for row in section['bars']} == {100, 112}


@pytest.mark.parametrize('seed', [21, 22, 23])
def test_another_songs_score_is_refused(seed):
    result = run(make(seed=3), perform(make(seed=seed)))
    assert result['score']['state'] == 'unmatched'
    assert result['score']['message'] == score_take.UNMATCHED
    assert 'bars' not in result['score']


def test_a_section_that_could_be_several_places_is_refused():
    bar = make(seed=3, meters=[16])['events']
    score = {'events': [{**e, 'grid_tick': e['grid_tick'] + 16 * i} for i in range(32) for e in bar],
             'notation': {'bpm': 100, 'bars': [{'ticks': 16, 'bpm': 100}] * 32}}
    result = run(score, perform(score, 9, 24))
    assert result['score']['state'] == 'unmatched'
    assert all('마디' not in spot['label'] and 'bar_start' not in spot for spot in result['spots'])


def test_a_bar_left_out_is_reported():
    score = make(seed=3)
    result = run(score, perform(score, drop=(10,)))
    assert result['score']['state'] == 'aligned'
    assert 10 in result['score']['missing'] and len(result['score']['missing']) <= 5


def test_spots_carry_score_bar_numbers():
    """Bars 13 to 16 of the score are played 7% fast."""
    score = make(seed=3)
    bars = score['notation']['bars']
    played = [{**b, 'bpm': 107} if 12 <= i < 16 else b for i, b in enumerate(bars)]
    audio = perform({'events': score['events'], 'notation': {**score['notation'], 'bars': played}}, 9, 24)
    result = run(score, audio)
    assert result['score']['state'] == 'aligned' and result['score']['first_bar'] == 9
    spot = result['spots'][0]
    assert spot['direction'] == 'fast'
    assert 12 <= spot['bar_start'] <= 14 and 15 <= spot['bar_end'] <= 17
    assert '마디' in spot['label']


def test_an_edited_target_scales_the_written_tempo():
    score = make(seed=3, bpms=TEMPOS)
    result = run(score, perform(score), target=104)
    assert result['score']['state'] == 'aligned'
    assert {row['reference'] for row in result['score']['bars']} == {104.0, 116.5}


def test_written_hats_are_played_and_only_the_extra_two_count_in():
    """C4: the score opens with four hi-hats; two more are counted before them."""
    score = make(seed=3, intro_hats=1)
    audio = perform(score, lead=2.2, extra=[(1.0, 'hat'), (1.6, 'hat')])
    result = run(score, audio)
    assert result['score']['state'] == 'aligned' and result['score']['first_bar'] == 1
    assert result['count_in']['count'] == 2
    assert result['start_time'] == pytest.approx(2.2, abs=.05)
    alone = run(score, perform(score, lead=1.0))
    assert alone['count_in']['count'] == 0 and alone['start_time'] == pytest.approx(1.0, abs=.05)
    forced = run(score, audio, count_in='played')
    assert forced['count_in']['count'] == 0 and forced['start_time'] == pytest.approx(1.0, abs=.05)


def test_human_like_hits_still_place_the_take():
    """Soft hats lost, snares heard as something else and loose timing are weak evidence."""
    score = make(seed=3)
    rng = np.random.default_rng(0)
    onsets = []
    for tick in sorted({e['grid_tick'] for e in score['events']}):
        if not 128 <= tick < 320 or rng.random() < .1:
            continue
        names = {e['instrument'] for e in score['events'] if e['grid_tick'] == tick}
        bands = ['kick'] if 'kick' in names else ['snare'] if 'snare' in names and rng.random() < .7 else ['cymbal']
        onsets.append({'time': 1 + (tick - 128) * .15 + .02 * rng.standard_normal(), 'bands': bands, 'level': 1.0})
    placed = score_take.locate(score, onsets, 1.0)
    assert (placed['bars'][0]['bar'], placed['bars'][-1]['bar']) == (9, 20)
    other = score_take.locate(make(seed=31), onsets, 1.0, start_bar=9)
    assert other is None


def states(score, audio, **options):
    section = run(score, audio, **options)['score']
    assert section['state'] == 'aligned'
    return section, {row['bar']: row['state'] for row in section['bars']}


def faster(score, speed):
    """The same notes with some bars played at another speed."""
    bars = [{**b, 'bpm': b['bpm'] * speed.get(i + 1, 1)} for i, b in enumerate(score['notation']['bars'])]
    return {'events': score['events'], 'notation': {**score['notation'], 'bars': bars}}


def test_each_bar_says_how_it_went():
    score = make(seed=3)
    noise = [(1.0 + 20 * 2.4 + .15 + .3 * k, 'snare') for k in range(8)]  # between the notes of bar 21
    played = faster(score, {7: 1.07, 8: 1.07})
    section, state = states(score, perform(played, drop=(16,), extra=[(t - 2 * 2.4 * (1 - 1 / 1.07), n) for t, n in noise]))
    assert {bar for bar, value in state.items() if value == 'fast'} == {7, 8}
    assert state[16] == 'missing' and state[21] == 'extra'
    assert all(value == 'ok' for bar, value in state.items() if bar not in (7, 8, 16, 21))
    assert section['bar_count'] == 24 and section['end'] > section['bars'][-1]['time']


def test_bar_states_follow_written_changes_and_leave_unplayed_bars_out():
    score = make(seed=9, bpms=TEMPOS)
    section, state = states(score, perform(faster(score, {17: .93, 18: .93}), 7, 20))
    assert list(state) == list(range(7, 21)) and section['bar_count'] == 24
    assert {bar for bar, value in state.items() if value != 'ok'} == {17, 18} and state[17] == 'slow'
    _, state = states(make(seed=8, meters=METERS), perform(make(seed=8, meters=METERS)))
    assert set(state.values()) == {'ok'}


def test_bar_state_edges():
    plain = {'missing': False, 'extra': False, 'empty': False}
    assert [score_take.bar_state(plain, bpm, 100.0) for bpm in (98.0, 102.0, 97.9, 102.1)] == ['ok', 'ok', 'slow', 'fast']
    assert score_take.bar_state({**plain, 'empty': True}, 130.0, 100.0) == 'rest'
    assert score_take.bar_state({**plain, 'missing': True, 'extra': True}, 100.0, 100.0) == 'missing'


def with_rests(score, *empty):
    """The same score with nothing written in some bars."""
    starts = np.concatenate(([0], np.cumsum([b['ticks'] for b in score['notation']['bars']])))
    return {**score, 'events': [e for e in score['events']
                                if int(np.searchsorted(starts, e['grid_tick'], side='right')) not in empty]}


def loosely(score, first, seed=2):
    """Hits 20 ms loose, at a pace that wanders 3 percent each way."""
    rng = np.random.default_rng(seed)
    pace = faster(score, {i + 1: 1 + .03 * float(np.sin(i / 3)) for i in range(len(score['notation']['bars']))})
    bars = pace['notation']['bars']
    starts = np.concatenate(([0], np.cumsum([b['ticks'] for b in bars])))
    seconds = np.concatenate(([0], np.cumsum([b['ticks'] * 15 / b['bpm'] for b in bars])))
    return kit(sorted((np.interp(e['grid_tick'], starts, seconds) - seconds[first - 1] + 1.5 + .02 * rng.standard_normal(),
                       SOUND.get(e['instrument'], e['instrument'])) for e in score['events'] if e['grid_tick'] >= starts[first - 1]))


@pytest.mark.parametrize('human', [False, True])
@pytest.mark.parametrize('rests,named,first', [
    ((1,), 1, 2), ((1, 2), 1, 3), ((1, 2), 2, 3),  # before the playing begins
    ((10, 11), 10, 12), ((10, 11), 11, 12),  # in the middle
])
def test_naming_a_resting_bar_starts_at_the_next_written_note(rests, named, first, human):
    score = with_rests(make(seed=3), *rests)
    audio = loosely(score, first) if human else perform(score, first)
    section = run(score, audio, start_bar=named)['score']
    assert section['state'] == 'aligned'
    assert (section['first_bar'], section['last_bar'], section['start_bar']) == (first, 24, named)
    told = run(score, audio, start_bar=first)['score']
    assert told['bars'] == section['bars']


def test_a_resting_bar_does_not_excuse_a_wrong_start_or_another_song():
    score = with_rests(make(seed=3), 1, 2, 10, 11)
    for audio, named in ((perform(score, 12), 2), (perform(score, 3), 10), (perform(score, 5), 1),
                         (perform(make(seed=21)), 2), (loosely(make(seed=22), 1), 10)):
        assert run(score, audio, start_bar=named)['score']['state'] == 'unmatched'


def test_nothing_written_after_the_named_bar_is_unmatched():
    score = with_rests(make(seed=3), 23, 24)
    audio = perform(score, 3)
    for named in (23, 24):
        section = run(score, audio, start_bar=named)['score']
        assert section['state'] == 'unmatched' and section['start_bar'] == named
