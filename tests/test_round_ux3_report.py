"""Report gates using the existing FIX1 onsets and explicit grading boundaries."""
from collections import Counter

import pytest

from backend.app.practice.compare import compare
from backend.app.practice.report import build_report
from test_round_fix1 import chart, take


def scored(stop=32, start=1, end=32, silence=(), half=False):
    data = chart([16] * 32, [120] * 32)
    played = take(data, 7, start=start, stop=stop)
    played = [hit for hit in played if int((hit['onset'] - 1.98) / 2) + start not in silence]
    if half:
        played = [hit for hit in played if hit['onset'] < 2 + (stop - start) * 2 + 1.1]
    result = compare(data[0], 120, played, bars=data[1], start_bar=start, end_bar=end, start_seconds=2)
    result['range'] = {'start_bar': start, 'end_bar': end, 'start_bpm': None}
    return build_report(result, score={'events': data[0], 'notation': {'bpm': 120, 'bars': data[1]}})


@pytest.mark.parametrize('stop,half', [(1, False), (3, False), (12, False), (31, False), (12, True)])
def test_whole_chart_stops(stop, half):
    report = scored(stop, half=half)
    assert report['last_played_bar'] == stop
    assert report['ended_early']
    assert report['ok_ratio'] == 1
    assert [row['state'] for row in report['measures'][stop:]] == ['not_played'] * (32 - stop)
    assert report['cards'] == []


def test_middle_silence_and_selected_range_are_counted():
    report = scored(silence={9, 10, 11, 12})
    assert [row['state'] for row in report['measures'][8:12]] == ['missed'] * 4
    assert report['last_played_bar'] == 32
    report = scored(12, 9, 16)
    assert [row['state'] for row in report['measures'][4:]] == ['missed'] * 4
    assert report['last_played_bar'] == 12
    assert not report['ended_early']


def fixture(*bars, whole_score=None):
    counts = []
    notes = []
    for index, (statuses, extra) in enumerate(bars):
        tally = Counter(statuses)
        counts.append({'index': index, 'extra': extra,
                       **{status: tally[status] for status in ('ok', 'early', 'late', 'missed')}})
        notes.extend({'status': status, 'instrument': 'kick', 'family': 'kick', 'grid_tick': 16 * index + tick}
                     for tick, status in enumerate(statuses))
    return build_report({'notes': notes, 'measures': counts, 'score_bpm': 120, 'played_bpm': 120,
                         'range': {'start_bar': 1, 'end_bar': len(bars)}}, whole_score=whole_score)


def bar(ok=0, missed=0, early=0, late=0, extra=0):
    return (['ok'] * ok + ['missed'] * missed + ['early'] * early + ['late'] * late, extra)


def test_state_boundaries_and_card_ties():
    report = fixture(bar(8, 2), bar(2, 8, extra=5), bar(3, 7, extra=5), bar(2, 8, extra=4),
                     bar(7, 1, 1, 1), bar(7, 0, 1, 2), bar(7, 0, 2, 1),
                     bar(7, 1, 1, 1), bar(), bar(7, 0, 1, 2), bar(8, 2), bar(missed=10))
    assert [row['state'] for row in report['measures']] == [
        'ok', 'unclear', 'missed', 'missed', 'missed', 'late', 'early', 'missed',
        'rest', 'late', 'ok', 'not_played']
    assert report['excluded_measures'] == 1
    assert report['counts'] == {'ok': 56, 'missed': 19, 'early': 6, 'late': 7}
    assert report['ok_ratio'] == pytest.approx(56 / 88)
    assert [(card['start_bar'], card['end_bar'], card['status']) for card in report['cards']] == [
        (3, 6, 'missed'), (7, 8, 'early'), (10, 10, 'late')]
    assert report['headline'] == '다시 맞춰 볼 곳이 많아요'
    assert report['cards'][0]['reason'] == '킥 16개를 빠뜨렸어요'


@pytest.mark.parametrize('ok,headline', [
    (95, '아주 잘 맞았어요'), (94, '대체로 잘 맞았어요'), (85, '대체로 잘 맞았어요'),
    (84, '흔들린 곳이 있어요'), (65, '흔들린 곳이 있어요'), (64, '다시 맞춰 볼 곳이 많아요'),
])
def test_conclusion_boundaries(ok, headline):
    assert fixture(bar(ok, 100 - ok))['headline'] == headline


def test_no_judgment_when_all_notes_excluded():
    report = fixture(bar(missed=8, extra=4), bar())
    assert report['ok_ratio'] is None
    assert report['headline'] == '판단하기 어려워요'
    assert report['excluded_measures'] == 1


def test_late_precedes_early_on_a_tie():
    report = fixture(bar(6, 0, 2, 2))
    assert report['measures'][0]['state'] == 'late'
    assert report['cards'][0]['status'] == 'late'


@pytest.mark.parametrize('problem', [1, 3, 5])
def test_retry_expands_through_rests_and_pickup(problem):
    bars = [bar(2), bar(), bar(7), bar(), bar(2)]
    bars[problem - 1] = bar(missed=7 if problem == 3 else 2)
    report = fixture(*bars, whole_score=False)
    card, = report['cards']
    selected = card['practice_range']
    assert card['start_bar'] == problem
    assert selected['start_bar'] <= problem <= selected['end_bar']
    assert sum(len(notes) for notes, _ in bars[selected['start_bar'] - 1:selected['end_bar']]) >= 8


def test_short_chart_retry_has_all_available_notes():
    report = fixture(bar(missed=2), bar(), bar(2))
    assert report['cards'][0]['practice_range'] == {'start_bar': 1, 'end_bar': 3}
