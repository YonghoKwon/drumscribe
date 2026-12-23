"""Screen inputs added to tempo.py leave existing inputs' results as they were.

The values are what tag round-b1-engine-freeze-2 gives for the same inputs.
"""
import numpy as np
import pytest

from backend.app.practice import tempo
from scripts.round_b1_eval import SR, groove, kit

BEATS = np.arange(65) * .5 + .5
RAMP = np.concatenate(([.5], .5 + np.cumsum(60 / np.linspace(120, 128, 64))))
CASES = {'steady': (BEATS, 2, 120, {}), 'ramp': (RAMP, 2, 120, {}), 'no_target': (BEATS, 2, None, {}),
         'halved': (BEATS, 2, None, {'beat_factor': .5}), 'sixteenths': (BEATS, 4, 100, {}),
         'far': (BEATS, 2, 90, {}), 'counted': (BEATS, 2, 120, {'count_in': 'played'})}
FROZEN = {'steady': {'bpm': 119.97, 'keep': 1.0, 'even': 5.2, 'trend': -0.2, 'beats': 64, 'spots': [], 'message': '목표 120에 평균 120.0 BPM. 빠르기를 잘 지켰어요.', 'curve': 7797.55, 'points': 65},
          'ramp': {'bpm': 123.9, 'keep': 0.308, 'even': 4.8, 'trend': 5.1, 'beats': 64, 'spots': ['0:15~0:31 (8~17마디) 5% 빨라짐'], 'message': '목표 120에 평균 123.9 BPM. 후반으로 갈수록 빨라졌어요.', 'curve': 8057.1, 'points': 65},
          'no_target': {'bpm': 119.97, 'keep': 1.0, 'even': 5.2, 'trend': -0.2, 'beats': 64, 'spots': [], 'message': '평균 120.0 BPM. 빠르기를 잘 지켰어요.', 'curve': 7797.55, 'points': 65},
          'halved': {'bpm': 59.99, 'keep': 1.0, 'even': 4.8, 'trend': -0.1, 'beats': 32, 'spots': [], 'message': '평균 60.0 BPM. 빠르기를 잘 지켰어요.', 'curve': 1919.75, 'points': 32},
          'sixteenths': {'bpm': 119.97, 'keep': 0.0, 'even': 5.5, 'trend': -0.1, 'beats': 64, 'spots': ['0:00~0:32 (1~17마디) 20% 빨라짐'], 'message': '목표 100에 평균 120.0 BPM. 빠르기가 많이 흔들렸어요.', 'curve': 7797.75, 'points': 65},
          'far': {'bpm': 119.97, 'keep': 0.0, 'even': 5.2, 'trend': -0.2, 'beats': 64, 'spots': ['0:00~0:32 (1~17마디) 33% 빨라짐'], 'message': '목표 90에 평균 120.0 BPM. 빠르기가 많이 흔들렸어요.', 'curve': 7797.55, 'points': 65},
          'counted': {'bpm': 119.97, 'keep': 1.0, 'even': 5.2, 'trend': -0.2, 'beats': 64, 'spots': [], 'message': '목표 120에 평균 120.0 BPM. 빠르기를 잘 지켰어요.', 'curve': 7797.55, 'points': 65}}


@pytest.mark.parametrize('name', CASES)
def test_frozen_results(name):
    beats, per_beat, target, options = CASES[name]
    result = tempo.analyze(kit(groove(beats, per_beat, jitter=.008, seed=4)), SR, target, **options)
    want = FROZEN[name]
    assert result['bpm_average'] == pytest.approx(want['bpm'], abs=.005)
    assert (result['keep']['ratio'], result['even']['ms'], result['trend']['percent']) == \
        (want['keep'], want['even'], want['trend'])
    assert (result['beats'], result['message']) == (want['beats'], want['message'])
    assert [spot['label'] for spot in result['spots']] == want['spots']
    assert len(result['curve']) == want['points']
    assert sum(row['bpm'] for row in result['curve']) == pytest.approx(want['curve'], abs=.05)


def test_near_target_takes_the_target_as_the_beat():
    audio = kit(groove(BEATS, 2, jitter=.008, seed=4))
    far = tempo.analyze(audio, SR, 60)
    near = tempo.analyze(audio, SR, 60, near_target=True)
    assert near['bpm_average'] == pytest.approx(60, abs=.3)
    assert far['state'] == near['state'] == 'ok'
