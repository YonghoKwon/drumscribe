"""Offline tempo check on self-synthesised playing."""
import json

import numpy as np
import pytest

from backend.app.practice import tempo
from scripts.round_b1_eval import SR, groove, kit, stick

BEATS = np.arange(65) * .5 + .5  # 120 BPM


def run(hits, target=120, **options):
    return tempo.analyze(kit(hits), SR, target, **options)


def test_steady_playing_reads_good_whenever_it_starts():
    result = run(groove(BEATS + .08, jitter=.008))
    json.dumps(result)
    assert result['state'] == 'ok'
    assert result['bpm_average'] == pytest.approx(120, abs=.3)
    assert result['first_hit'] == pytest.approx(.58, abs=.05)
    assert (result['keep']['key'], result['even']['key'], result['trend']['key']) == ('good', 'even', 'same')
    assert result['spots'] == [] and result['count_in']['count'] == 0


def test_speeding_up_is_located():
    steps = np.concatenate((np.full(24, .5), np.full(16, .5 / 1.07), np.full(24, .5)))
    result = run(groove(np.concatenate(([.5], .5 + np.cumsum(steps)))))
    spot = result['spots'][0]
    assert spot['direction'] == 'fast' and 5 <= spot['percent'] <= 9
    assert spot['start'] < 16 and spot['end'] > 17  # the fast part runs 12.5 to 20 s
    assert '빨라짐' in spot['label']


def test_rest_splits_and_short_take_is_refused():
    later = np.arange(33) * .5 + 40
    result = run(groove(BEATS[:33]) + groove(later))
    assert len(result['segments']) == 2
    assert result['bpm_average'] == pytest.approx(120, abs=.3)
    short = run(groove(BEATS[:9]))
    assert short['state'] == 'too_short' and short['message'] == '분석하기엔 짧아요'
    assert tempo.analyze(np.zeros(SR * 5, np.float32), SR)['state'] == 'too_short'


def test_beat_unit_can_be_halved():
    auto = run(groove(BEATS), None)
    half = run(groove(BEATS), None, beat_factor=.5)
    assert auto['bpm_average'] == pytest.approx(120, abs=.3)
    assert half['bpm_average'] == pytest.approx(60, abs=.3)


def counted(count, spacing=.5, sound='hat'):
    hits = groove(np.arange(33) * .5 + 6)
    leading = [(6 - spacing * k, 'hat') for k in range(count, 0, -1)]
    if sound == 'hat':
        return kit(leading + hits)
    audio = kit(hits)
    click = .2 * stick()
    for at, _ in leading:
        audio[int(at * SR):int(at * SR) + len(click)] += click.astype(np.float32)
    return audio


@pytest.mark.parametrize('count,spacing,sound', [(2, .5, 'hat'), (4, .43, 'stick'), (8, .25, 'hat')])
def test_count_in_is_left_out_and_can_be_overridden(count, spacing, sound):
    audio = counted(count, spacing, sound)
    result = tempo.analyze(audio, SR, 120)
    assert result['count_in']['count'] == count
    assert result['start_time'] == pytest.approx(6, abs=.05)
    assert f'{count}번 세고' in result['count_in']['label']
    played = tempo.analyze(audio, SR, 120, count_in='played')
    assert played['count_in']['count'] == 0
    assert played['start_time'] == pytest.approx(6 - spacing * count, abs=.05)


def test_nine_or_more_hats_are_playing_unless_forced():
    audio = counted(12)
    result = tempo.analyze(audio, SR, 120)
    assert result['count_in']['count'] == 0 and result['start_time'] == pytest.approx(0, abs=.05)
    assert tempo.analyze(audio, SR, 120, count_in='count')['count_in']['count'] == 12


def pattern(bpm, fractions, beats=64):
    """Kick/snare on the beats, hi-hat at the given fractions of each beat."""
    rng = np.random.default_rng(5)
    hits = []
    for beat in range(beats):
        for part in fractions:
            at = .5 + (beat + part) * 60 / bpm + .006 * rng.standard_normal()
            hits.append((at, 'hat'))
            if not part:
                hits.append((at, 'kick' if beat % 2 == 0 else 'snare'))
    return hits


FEELS = {'shuffle': (130, (0, 2 / 3)), 'triplet': (96, (0, 1 / 3, 2 / 3)), 'fast': (190, (0, .5))}


@pytest.mark.parametrize('feel', FEELS)
def test_a_target_is_not_traded_for_another_metre(feel):
    bpm, fractions = FEELS[feel]
    result = run(pattern(bpm, fractions), bpm)
    assert result['bpm_average'] == pytest.approx(bpm, rel=.005)


@pytest.mark.parametrize('ratio', [.75, 1.3])
def test_playing_far_from_the_target_is_still_followed(ratio):
    result = run(pattern(96 * ratio, (0, .5)), 96)
    assert result['bpm_average'] == pytest.approx(96 * ratio, rel=.005)


def test_soft_drum_strokes_leading_into_the_playing_belong_to_it():
    hits = groove(np.arange(33) * .5 + 2.45)
    audio = kit(hits)
    soft = .08 * kit([(2.0, 'snare'), (2.15, 'snare')], tail=.2)
    audio[:len(soft)] += soft
    result = tempo.analyze(audio, SR, 120)
    assert result['count_in']['count'] == 0
    assert result['first_hit'] == pytest.approx(2.0, abs=.05)


def test_counting_in_eighths_over_soft_playing_is_still_a_count():
    audio = .1 * kit(groove(np.arange(33) * .5 + 6))
    click = (.2 * stick()).astype(np.float32)
    for at in 6 - .23 * np.arange(1, 5):
        audio[int(at * SR):int(at * SR) + len(click)] += click
    result = tempo.analyze(audio, SR, 120)
    assert result['count_in']['count'] == 4
    assert result['first_hit'] == pytest.approx(6, abs=.05)
