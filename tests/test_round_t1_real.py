import json
from scripts.round_t1_real import evaluate, song, UNIT


def test_clock_and_degraded_predictions(tmp_path):
    ticks = [0, 12, 28, 44, 60, 76, 92, 108, 124, 140, 156]
    times = [2, 4, 6, 9, 11, 14, 17, 20, 23, 26, 29]
    events = [
        dict(grid_tick=t, instrument='closed_hat') for t in [12, 16, 28, 124, 140]
    ]

    def write(name, obj):
        (tmp_path / name).write_text(json.dumps(obj))

    write('clock.json', dict(ticks=ticks, times=times))
    write(
        'score.json',
        dict(
            events=events,
            notation=dict(bars=[dict(ticks=b - a) for a, b in zip(ticks, ticks[1:])]),
        ),
    )
    pred = [dict(onset=t + 0.075, instrument='closed_hat') for t in [4, 4.5, 6, 23, 26]]
    pred.append(dict(onset=29.01, instrument='ride'))
    write('raw-good.json', dict(events=pred))
    good = song(tmp_path, 'good')
    assert good['micro']['f1'] == 1 and good['intro'] == dict(ref=4, tp=4)
    assert good['shift_ms'] == -25
    pred.pop(0)
    pred[1]['instrument'] = 'ride'
    write('raw-bad.json', dict(events=pred))
    bad = song(tmp_path, 'bad')
    assert bad['micro']['f1'] == 6 / 9 and bad['confusion']['closed_hat']['ride'] == 1


def test_one_to_one_and_chord_confusion():
    ref = [(0, 'closed_hat'), (0, 'ride'), (UNIT, 'closed_hat')]
    pred = [(0, 'ride'), (UNIT, 'ride'), (UNIT, 'ride')]
    result = evaluate(ref, pred)
    assert result['group']['cymbal']['tp'] == 1
    assert result['confusion']['ride'] == {'ride': 1}
    assert result['confusion']['closed_hat'] == {'ride': 1, '<miss>': 1}


def test_exact_submillisecond_shift_at_tolerance_boundary():
    # Two hits agree at only one displacement in the allowed interval.
    out = evaluate(
        [(0, 'kick'), (UNIT, 'kick')],
        [(50_123_456, 'kick'), (UNIT - 49_876_544, 'kick')],
    )
    assert out['micro']['tp'] == 2 and out['shift_ms'] == -0.123456


def test_f5b_synthetic_clock_when_available(tmp_path):
    from pathlib import Path
    import pytest

    path = Path(__file__).resolve().parents[1] / 'var/qa/round-f5b/probe.json'
    if not path.is_file():
        pytest.skip('local synthetic F5B clock fixture is absent')
    data = json.loads(path.read_bytes())
    times = data['times']
    score, raw = [], []
    for i, (tick, onset) in enumerate(data['truth']):
        instrument = ('closed_hat', 'snare', 'kick', 'ride')[i % 4]
        score.append(dict(grid_tick=tick, instrument=instrument))
        raw.append(dict(onset=onset, instrument=instrument))
    for name, obj in {
        'clock': dict(times=times, ticks=[i * 16 for i in range(len(times))]),
        'score': dict(
            events=score, notation=dict(bars=[dict(ticks=16)] * (len(times) - 1))
        ),
        'raw-main': dict(events=raw),
        'raw-drop': dict(events=raw[1:]),
        'raw-swap': dict(events=[dict(raw[0], instrument='mid_tom'), *raw[1:]]),
    }.items():
        (tmp_path / (name + '.json')).write_text(json.dumps(obj))
    n = len(raw)
    assert song(tmp_path, 'main')['micro']['f1'] == 1
    assert song(tmp_path, 'drop')['micro']['f1'] == 2 * (n - 1) / (2 * n - 1)
    assert song(tmp_path, 'swap')['micro']['f1'] == (n - 1) / n
