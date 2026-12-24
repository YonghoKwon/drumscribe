"""Grading gates using transformations of the existing practice onset fixture."""
import json
import math
from pathlib import Path
import random

import pytest

from backend.app.practice.compare import compare, default_tolerance_ms
from test_practice import BPM, done_job, perform, rock_score


SEEDS = (7, 13, 23, 37, 53)
BASELINE = Path(__file__).resolve().parents[1] / 'var/qa/round-fix1/main.json'


def regression_cases(seed):
    score = rock_score()
    rng = random.Random(seed)
    for name, ratio in [('exact', 1.0), ('fast', 1.15), ('slow', 0.9), ('early', 1.0),
                        ('late', 1.0), ('missed', 1.1), ('extra', 1.0), ('drift', 1.0), ('stop', 0.9)]:
        played = perform(
            [e for e in score if not (name == 'missed' and e['instrument'] == 'kick' and e['grid_tick'] % 16 == 6)
             and not (name == 'stop' and e['grid_tick'] >= 128)], ratio,
            shift=lambda e: rng.gauss(0, .005) + (
                -.045 if name == 'early' and e['instrument'] == 'snare' else
                .045 if name == 'late' and e['instrument'] == 'snare' else 0),
            warp=(lambda tick: 256/.09*math.log1p(.09*tick/256)) if name == 'drift' else lambda tick: tick,
        )
        if name == 'extra':
            played.extend(dict(onset=3+(bar*16+10)*15/BPM, instrument='kick') for bar in (1, 5, 9))
        yield name, score, played


@pytest.mark.parametrize('seed', SEEDS)
def test_r1(seed, r1_options):
    if not BASELINE.exists():
        pytest.skip(f'Local main comparison baseline absent: {BASELINE}')
    baseline = json.loads(BASELINE.read_bytes())[str(seed)]
    for name, events, played in regression_cases(seed):
        result = compare(events, BPM, played, **r1_options)
        expected = baseline[name]
        assert [(n['grid_tick'], n['instrument'], n['status']) for n in result['notes']] == [
            (n['grid_tick'], n['instrument'], n['status']) for n in expected['notes']], name
        for actual, saved in zip(result['notes'], expected['notes']):
            if saved['offset_ms'] is not None:
                assert abs(actual['offset_ms'] - saved['offset_ms']) <= .10000001, name
        assert [e['instrument'] for e in result['extras']] == [e['instrument'] for e in expected['extras']], name


@pytest.fixture(params=[{}, {'bars': [{'ticks': 16, 'bpm': BPM} for _ in range(16)]}], ids=['legacy', 'bars'])
def r1_options(request):
    return request.param


def chart(lengths, bpms, *, repeated=False, trim=False, twelve=False):
    ticks, seconds = [0], [0.]
    events = []
    source = rock_score(len(lengths))
    for i, (length, bpm) in enumerate(zip(lengths, bpms)):
        source_bar = 1 if repeated else i
        bar_events = [e for e in source if e['grid_tick']//16 == source_bar]
        if twelve:
            bar_events = bar_events[:12]
        for e in bar_events:
            tick = e['grid_tick'] % 16
            if tick >= length:
                continue
            if trim and e['instrument'] == 'closed_hat' and (tick == 2 or i % 2 == 0 and tick == 10):
                continue
            events.append(dict(e, grid_tick=ticks[-1]+tick))
        ticks.append(ticks[-1]+length)
        seconds.append(seconds[-1]+length*15/bpm)
    return events, [dict(ticks=l, bpm=b) for l, b in zip(lengths, bpms)], ticks, seconds


def written_hits(chart_data, start=1, stop=None):
    events, bars, ticks, seconds = chart_data
    for i in range(start-1, stop or len(bars)):
        for note in events:
            tick = note['grid_tick']
            if ticks[i] <= tick < ticks[i+1]:
                time = seconds[i]-seconds[start-1]+(tick-ticks[i])*15/bars[i]['bpm']
                yield note, time, 15/bars[i]['bpm']


def take(chart_data, seed, *, start=1, stop=None, ratio=1., lead=2., prepare=False):
    rng = random.Random(seed)
    performed = [dict(onset=lead+time/ratio+rng.gauss(0, .005), instrument=note['instrument'])
                 for note, time, _ in written_hits(chart_data, start, stop)]
    if prepare:
        performed.extend(dict(onset=lead-delta, instrument='side_stick') for delta in (1.5, 1., .5))
    return performed


def check_perfect(result, events, *, missed=0):
    summary = result['summary']
    assert summary['notes'] == events
    assert summary['missed'] == missed
    assert summary['ok'] == events-missed
    assert summary['extra'] == 0


def within_tolerance(result, data, played, *, start=1, stop=None, ratio=1., lead=2.):
    expected = list(written_hits(data, start, stop))
    assert result['summary']['notes'] == len(expected)
    assert result['summary']['missed'] == result['summary']['extra'] == 0
    statuses = note_statuses(result)
    outside = []
    for (note, time, sixteenth), hit in zip(expected, played):
        error = (hit['onset'] - (lead + time/ratio)) * 1000
        limit = default_tolerance_ms(sixteenth/ratio)
        key = (note['grid_tick'], note['instrument'])
        if abs(error) <= limit:
            assert statuses[key] == 'ok', (key, error, limit, statuses[key])
        else:
            outside.append((key, error, limit, statuses[key]))
    return outside


def note_statuses(result):
    return {(n['grid_tick'], n['instrument']): n['status'] for n in result['notes']}


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('start,end,stop,repeated,hint', [
    (9, 16, 16, False, 2.), (9, 16, 16, False, None), (9, 16, 16, True, 2.),
    (9, 9, 9, True, 2.), (9, 10, 10, True, 2.), (9, 16, 12, True, 2.),
    (9, 16, 16, True, 1.7), (9, 16, 16, True, 2.3),
])
def test_partial(seed, start, end, stop, repeated, hint):
    data = chart([16]*32, [120]*32, repeated=repeated)
    events, _, ticks, _ = data
    played = take(data, seed, start=start, stop=stop, prepare=hint is not None)
    result = compare(events, 120, played, start_bar=start, end_bar=end, start_seconds=hint)
    wanted = [e for e in events if ticks[start-1] <= e['grid_tick'] < ticks[end]]
    check_perfect(result, len(wanted), missed=sum(e['grid_tick'] >= ticks[stop] for e in wanted))
    assert [m['index'] for m in result['measures']] == list(range(start-1, end))
    assert all(n['status'] == ('missed' if n['grid_tick'] >= ticks[stop] else 'ok') for n in result['notes'])


def test_short_range():
    with pytest.raises(ValueError, match='Too few notes'):
        compare(rock_score(), BPM, perform(rock_score()), start_bar=1, end_bar=1,
                bars=[dict(ticks=4, bpm=BPM)] + [dict(ticks=16, bpm=BPM)]*16)


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('bpm', [132, 150, 80, 60])
def test_tempo_change(seed, bpm, record_property):
    data = chart([16]*32, [120]*16+[bpm]*16, trim=True)
    events, bars, _, _ = data
    assert len(events) == 392
    played = take(data, seed)
    result = compare(events, 120, played, bars=bars)
    record_property('outside_tolerance', json.dumps(within_tolerance(result, data, played)))
    assert abs(result['summary']['tempo_drift_percent']) < .5
    assert result['measures'][15]['bpm'] == pytest.approx(120, abs=1)
    assert result['measures'][16]['bpm'] == pytest.approx(bpm, abs=1)


METERS = [[12]*32, [12]*16, [16]*4+[8]+[16]*11, [4]+[16]*15]


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('lengths', METERS, ids=['3-4', '6-8', 'mixed', 'pickup'])
def test_meter(seed, lengths, record_property):
    data = chart(lengths, [120]*len(lengths))
    events, bars, ticks, _ = data
    played = take(data, seed)
    result = compare(events, 120, played, bars=bars)
    record_property('outside_tolerance', json.dumps(within_tolerance(result, data, played)))
    assert [m['index'] for m in result['measures']] == list(range(len(bars)))
    assert [m['ok']+m['early']+m['late'] for m in result['measures']] == [
        sum(a <= e['grid_tick'] < b for e in events) for a, b in zip(ticks, ticks[1:])]


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('ratio', [.5, .55, .6, .8, 1., 1.2])
def test_practice_speed(seed, ratio, record_property):
    data = chart([16]*16, [120]*16, twelve=True)
    events, bars, _, _ = data
    assert len(events) == 192
    played = take(data, seed, ratio=ratio)
    result = compare(events, 120, played, bars=bars, start_bpm=120*ratio)
    record_property('outside_tolerance', json.dumps(within_tolerance(result, data, played, ratio=ratio)))


@pytest.mark.parametrize('seed', SEEDS)
def test_combined(seed, record_property):
    data = chart([12]*32, [120]*12+[80]*20)
    events, bars, _, _ = data
    played = take(data, seed, start=9, stop=16, prepare=True)
    result = compare(events, 120, played,
                     bars=bars, start_bar=9, end_bar=16, start_seconds=2.)
    record_property('outside_tolerance', json.dumps(within_tolerance(result, data, played, start=9, stop=16)))


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('bpm', [60, 80, 132, 150])
def test_local_tempo_equivalence(seed, bpm, record_property):
    results = []
    for first in (120, bpm):
        data = chart([16]*32, [first]*16+[bpm]*16, trim=True)
        played = take(data, seed)
        for i, (note, _, length) in enumerate(written_hits(data)):
            # Exercise both sides of the allowed deviation, plus the matching limit.
            if note['instrument'] == 'snare':
                played[i]['onset'] += length * (.30 if note['grid_tick'] % 16 == 4 else .22)
            if note['instrument'] == 'kick' and note['grid_tick'] % 16 == 6:
                played[i]['onset'] -= length * .13
        result = compare(data[0], first, played, bars=data[1])
        results.append([n['status'] for n in result['notes'] if n['grid_tick'] >= 256])
    pairs = list(zip(*results, strict=True))
    assert len(pairs) == 196
    matches = sum(a == b for a, b in pairs)
    record_property('agreement', matches / len(pairs))
    assert matches / len(pairs) >= .99


STRICT_CASES = [('partial', [16]*32, [120]*32, 9, 16, False)]
STRICT_CASES += [(f'tempo-{bpm}', [16]*32, [120]*16+[bpm]*16, 1, 32, True)
                 for bpm in (60, 80, 132, 150)]
STRICT_CASES += [(label, lengths, [120]*len(lengths), 1, len(lengths), False)
                 for label, lengths in zip(('3-4', '6-8', 'mixed', 'pickup'), METERS)]


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('case', STRICT_CASES, ids=[case[0] for case in STRICT_CASES])
def test_strictness(seed, case, record_property):
    _, lengths, bpms, start, end, trim = case
    data = chart(lengths, bpms, trim=trim)
    events, bars, _, seconds = data
    written = list(written_hits(data, start, end))
    keys = [(e['grid_tick'], e['instrument']) for e, _, _ in written]
    played = take(data, seed, start=start, stop=end)
    kwargs = dict(bars=bars, start_bar=start, end_bar=end, start_seconds=2.)

    def grade(performance):
        return compare(events, bpms[0], performance, **kwargs)

    clean = note_statuses(grade(played))

    def check_errors(result, indexes, expected):
        statuses = note_statuses(result)
        accurate = sum(statuses[keys[i]] == expected for i in indexes)
        other = [key for i, key in enumerate(keys) if i not in indexes]
        changed = sum(statuses[key] != clean[key] for key in other)
        record_property(f'{expected}_accuracy', accurate / len(indexes))
        record_property(f'{expected}_others_changed', changed / len(other))
        assert accurate / len(indexes) >= .95, (expected, accurate, len(indexes))
        assert changed / len(other) <= .01, (expected, changed, len(other))

    for instrument, direction, status in [('snare', 1, 'late'), ('kick', -1, 'early')]:
        indexes = {i for i, (e, _, _) in enumerate(written) if e['instrument'] == instrument}
        for relative in (True, False):
            changes = [dict(e, onset=e['onset']+direction*(written[i][2]*.3 if relative else .060))
                       if i in indexes else e for i, e in enumerate(played)]
            result = grade(changes)
            if relative:
                check_errors(result, indexes, status)
            else:
                statuses = note_statuses(result)
                counts = {label: sum(statuses[keys[i]] == label for i in indexes)
                          for label in ('ok', 'early', 'late', 'missed')}
                record_property(f'{instrument}_60ms', json.dumps(counts))
                assert counts['ok'] == 0, counts

    missing = set(random.Random(seed).sample(range(len(played)), round(len(played)*.1)))
    check_errors(grade([hit for i, hit in enumerate(played) if i not in missing]), missing, 'missed')

    # Use ten interior times, with two per bar when the practice range is short.
    positions = [(i, tick) for i in range(start-1, end) for tick in (1, 3)][:10]
    added = [{'instrument': 'ride', 'onset': 2+seconds[i]-seconds[start-1]+tick*15/bpms[i]}
             for i, tick in positions]
    outside = [dict(instrument='ride', onset=t) for t in
               (1.0, 2+seconds[end]-seconds[start-1]+1)]
    result = grade(played+added+outside)
    extras = result['extras']
    assert len(extras) == 10
    assert [e['time'] for e in extras] == pytest.approx(sorted(e['onset'] for e in added), abs=.0001)
    statuses = note_statuses(result)
    changed = sum(clean[key] != statuses[key] for key in keys)
    record_property('extra_others_changed', changed / len(keys))
    assert changed / len(keys) <= .01


def test_practice_form_and_snapshot(client, monkeypatch):
    from backend.app.jobs import service as jobs
    from backend.app.pipeline import audio, transcribe
    from backend.app.practice import service as practice

    job_id, events = done_job(jobs)
    jobs.update(job_id, revision=4)
    endpoint = f'/api/jobs/{job_id}/practice'
    file = {'file': ('take.wav', b'placeholder for the stub decoder')}
    for form in ({'start_bar': '0'}, {'start_bar': '17'}, {'end_bar': '17'},
                 {'start_bar': '4', 'end_bar': '3'}, {'start_bar': '2.5'}, {'end_bar': ''},
                 {'start_seconds': '-1'}, {'start_seconds': 'inf'}, {'start_seconds': 'nan'},
                 {'start_bpm': '19.9'}, {'start_bpm': '401'}, {'revision': '-1'}):
        assert client.post(endpoint, files=file, data=form).status_code == 422, form
    mismatch = client.post(endpoint, files=file, data={'revision': '3'})
    assert mismatch.status_code == 409
    assert mismatch.json()['detail'] == '악보가 바뀌었어요. 다시 불러와 주세요'
    assert not (jobs.folder(job_id)/'practice').exists()

    queued = []
    monkeypatch.setattr(practice, 'submit', lambda *args: queued.append(args))
    monkeypatch.setattr(audio, 'decode', lambda source, destination: destination)
    response = client.post(endpoint, files=file, data=dict(
        start_bar=9, end_bar=12, start_seconds=3, start_bpm=BPM, revision=4))
    assert response.status_code == 202, response.text
    precise_url = response.json()['status_url']
    expected_range = dict(start_bar=9, end_bar=12, start_seconds=3., start_bpm=BPM)
    saved = client.get(precise_url).json()
    assert {key: saved[key] for key in expected_range} == expected_range
    assert saved['revision'] == 4

    response = client.post(endpoint, files=file)
    assert response.status_code == 202
    legacy_url = response.json()['status_url']
    events_path = jobs.folder(job_id)/'events.json'
    current = json.loads(events_path.read_bytes())
    current['events'] = [e for e in current['events'] if e['instrument'] != 'snare']
    jobs.write_json(events_path, current)
    jobs.update(job_id, revision=5)
    section = [e for e in events if 128 <= e['grid_tick'] < 192]
    monkeypatch.setattr(transcribe, 'transcribe', lambda _: {
        'events': perform(section, warp=lambda tick: tick-128)})
    practice.process(*queued[0])
    result = client.get(precise_url).json()['result']
    assert result['range'] == expected_range and result['score_revision'] == 4
    check_perfect(result, len(section))

    monkeypatch.setattr(transcribe, 'transcribe', lambda _: {'events': perform(current['events'])})
    practice.process(*queued[1])
    result = client.get(legacy_url).json()['result']
    assert result['range'] == dict(start_bar=1, end_bar=16, start_seconds=None, start_bpm=None)
    assert result['score_revision'] == 5
    check_perfect(result, len(current['events']))


@pytest.mark.parametrize('seed', SEEDS)
@pytest.mark.parametrize('instrument', ['china', 'splash', 'ride_bell'])
def test_extra_cymbal_articulations(seed, instrument):
    score = [dict(e, instrument=instrument) if e['instrument'] == 'crash' else e for e in rock_score()]
    dropped_tick = 64
    rng = random.Random(seed)
    played = perform([e for e in score if (e['grid_tick'], e['instrument']) != (dropped_tick, instrument)],
                     shift=lambda _: rng.gauss(0, .005))
    played.append(dict(instrument=instrument, onset=3+22*15/BPM))
    result = compare(score, BPM, played, bars=[dict(ticks=16, bpm=BPM)]*16)
    cymbals = [n for n in result['notes'] if n['instrument'] == instrument]
    assert len(cymbals) == 4
    assert [(n['family'], n['status']) for n in cymbals] == [
        ('cymbal', 'ok'), ('cymbal', 'missed'), ('cymbal', 'ok'), ('cymbal', 'ok')]
    assert result['summary']['ok'] == len(score)-1
    assert result['summary']['missed'] == 1
    assert [(e['instrument'], e['family']) for e in result['extras']] == [(instrument, 'cymbal')]


if __name__ == '__main__':
    BASELINE.write_text(json.dumps({
        seed: {name: compare(events, BPM, played) for name, events, played in regression_cases(seed)}
        for seed in SEEDS
    }, indent=2), encoding='utf-8')
