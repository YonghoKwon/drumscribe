"""ROUND-B2 B9: the last five tempo check recordings stay on this PC."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import pytest

from backend.app.jobs import service as jobs
from backend.app.practice import beat_check, recordings
from scripts.round_b1_eval import groove, kit
from tests.test_beat_check import check, client, files_under, wav  # noqa: F401
from tests.test_score_take import make, perform

ROOT = Path(__file__).resolve().parents[1]


def name(number):
    return f'{number:032x}'


def kept(client):
    return [row['id'] for row in client.get('/api/practice-recordings').json()]


def put_score(score, score_id='a' * 32, title='내 노래'):
    folder = jobs.JOBS / score_id
    folder.mkdir()
    (folder / 'state.json').write_text(json.dumps({'id': score_id, 'status': 'done', 'title': title}), encoding='utf-8')
    (folder / 'events.json').write_text(json.dumps(score), encoding='utf-8')
    (folder / 'score.musicxml').write_text('<score-partwise><part/></score-partwise>', encoding='utf-8')
    return score_id


@pytest.fixture
def take(tmp_path):
    return wav(tmp_path, kit(groove(np.arange(33) * .5 + .5)))


def entry(recording_id, **more):
    return dict(screen='beat', kind='analysis', title='악보 없이', target_bpm=None, bpm_average=120, keep_ratio=.8, even_ms=9,
                even_label='고르게', trend_label='그대로', spots=[], recording_id=recording_id, report={}) | more


def test_only_the_last_five_stay_whatever_came_of_them(client, take, tmp_path):
    score_id = put_score(make(seed=3))
    other = wav(tmp_path, perform(make(seed=21)))
    outsider = recordings.ROOT / 'my song.wav'
    outsider.write_bytes(b'mine')
    check(client, take, recording_id=name(1))
    assert check(client, other, recording_id=name(2), score_id=score_id)['result']['score']['state'] == 'unmatched'
    assert check(client, b'not audio at all', recording_id=name(3))['status'] == 'failed'
    for number in (4, 5):
        check(client, take, recording_id=name(number))
    assert kept(client) == [name(n) for n in (5, 4, 3, 2, 1)]
    check(client, take, recording_id=name(6))
    assert kept(client) == [name(n) for n in (6, 5, 4, 3, 2)]
    names = {f'{name(n)}{ending}' for n in range(2, 7) for ending in ('.wav', '.json')}
    assert set(files_under(recordings.ROOT)) == names | {'my song.wav'} and outsider.read_bytes() == b'mine'
    assert files_under(beat_check.root()) == []


def test_analysing_again_takes_no_new_place_and_keeps_one_entry(client, take):
    for number in range(1, 6):
        check(client, take, recording_id=name(number))
    first = client.post('/api/practice-log', json=entry(name(1))).json()
    client.post('/api/practice-log', json=entry(name(2)))
    # By its name alone, and sent again because the first answer was lost.
    stored = {'target': '100', 'start_bar': '3', 'title': '새 제목'}
    response = client.post('/api/beat-check', data={'recording_id': name(1), **stored})
    assert response.status_code == 202 and response.json()['recording_id'] == name(1)
    check(client, take, recording_id=name(1), **stored)
    assert sorted(kept(client)) == [name(n) for n in range(1, 6)]
    settings = client.get('/api/practice-recordings/' + name(1)).json()['settings']
    assert (settings['target'], settings['start_bar'], settings['title']) == (100, 3, '새 제목')
    again = client.post('/api/practice-log', json=entry(name(1), keep_ratio=.5)).json()
    assert (again['id'], again['date']) == (first['id'], first['date'])
    rows = [row for row in client.get('/api/practice-log').json() if row['recording_id'] == name(1)]
    assert [row['keep_ratio'] for row in rows] == [.5]


def test_switching_the_band_on_and_off_keeps_one_sound_and_one_entry(client, take, monkeypatch):
    from backend.app.pipeline import separate
    monkeypatch.setattr(separate, 'separate', lambda path, *_, **__: (path, {'stem_energies': {'drums': 1.0}}))
    check(client, take, recording_id=name(1), start_bar='3')
    for band in (True, False, True, False, True):
        response = client.post('/api/beat-check', data={'recording_id': name(1), 'start_bar': '3', 'with_band': band})
        while (state := client.get(response.json()['status_url']).json())['status'] not in ('done', 'failed'):
            time.sleep(.05)
        assert state['result']['with_band'] is band
        client.post('/api/practice-log', json=entry(name(1), with_band=band))
        settings = client.get('/api/practice-recordings/' + name(1)).json()['settings']
        assert (settings['with_band'], settings['start_bar']) == (band, 3)
        assert kept(client) == [name(1)] and len(files_under(recordings.ROOT)) == 2
        assert [row['with_band'] for row in client.get('/api/practice-log').json()] == [band]
    assert client.get(f'/api/practice-recordings/{name(1)}/audio').content == take


def test_entries_from_before_the_band_option_still_open(client):
    from backend.app.practice import log
    log.LOGS.mkdir(parents=True, exist_ok=True)
    old = {**entry(None), 'id': name(9), 'date': '2026-12-25T00:00:00+00:00'}
    (log.LOGS / f'{name(9)}.json').write_text(json.dumps(old), encoding='utf-8')
    assert client.get('/api/practice-log').json() == [old]
    assert client.post('/api/practice-log', json=entry(None)).json()['with_band'] is False


def test_sound_can_be_fetched_whole_and_in_parts(client, take):
    check(client, take, recording_id=name(1))
    url = f'/api/practice-recordings/{name(1)}/audio'
    whole = client.get(url)
    assert whole.content == take and whole.headers['content-type'] == 'audio/wav'
    part = client.get(url, headers={'Range': 'bytes=100-199'})
    assert part.status_code == 206 and part.content == take[100:200]


def test_deleting_the_entry_deletes_its_sound_only(client, take):
    for number in (1, 2):
        check(client, take, recording_id=name(number))
    row = client.post('/api/practice-log', json=entry(name(1))).json()
    assert client.delete('/api/practice-log/' + row['id']).status_code == 204
    assert kept(client) == [name(2)] and files_under(recordings.ROOT) == [name(2) + '.json', name(2) + '.wav']
    assert client.get(f'/api/practice-recordings/{name(1)}/audio').status_code == 404
    assert client.post('/api/beat-check', data={'recording_id': name(1)}).status_code == 410
    assert client.delete('/api/practice-recordings/' + name(2)).status_code == 204 and kept(client) == []
    for bad in ('nope', '..%2f..%2fx', 'A' * 32):
        assert client.get('/api/practice-recordings/' + bad).status_code == 404


def test_kept_before_a_refusal(client, take):
    jobs.PENDING.update('abcd')
    try:
        response = client.post('/api/beat-check', files={'file': ('a.wav', take)}, data={'recording_id': name(1)})
        assert response.status_code == 429
    finally:
        jobs.PENDING.clear()
    assert kept(client) == [name(1)]
    check(client, take, keep_recording='false')
    assert kept(client) == [name(1)]
    assert client.post('/api/beat-check', files={'file': ('a.wav', b'')}).status_code == 422
    assert client.post('/api/beat-check', data={'target': '100'}).status_code == 422
    assert client.post('/api/beat-check', data={'recording_id': '../x'}).status_code == 422
    assert kept(client) == [name(1)]


@pytest.mark.parametrize('broken', ['sound', 'record'])
def test_a_full_disk_costs_only_the_new_sound(client, take, monkeypatch, broken):
    for number in range(1, 6):
        check(client, take, recording_id=name(number))

    def full(source, output, *_):
        output.write(source.read(1000))
        raise OSError(28, 'No space left on device')

    real = recordings.shutil.copyfileobj
    if broken == 'sound':
        # The analysis copy uses the same function; only the kept file runs out of room.
        monkeypatch.setattr(recordings.shutil, 'copyfileobj',
                            lambda source, output, *rest: (full if output.name.endswith('.part') else real)(source, output, *rest))
    else:
        monkeypatch.setattr(recordings, '_write', lambda row: (_ for _ in ()).throw(OSError(28, 'No space left on device')))
    response = client.post('/api/beat-check', files={'file': ('a.wav', take)}, data={'recording_id': name(6)})
    assert response.status_code == 202 and response.json()['recording_id'] is None
    while client.get(response.json()['status_url']).json()['status'] not in ('done', 'failed'):
        time.sleep(.05)
    assert client.get(response.json()['status_url']).json()['result']['state'] == 'ok'
    assert kept(client) == [name(n) for n in range(5, 0, -1)]


def test_full_disk_leaves_the_others_as_they_were(take, monkeypatch):
    for number in range(1, 6):
        recordings.keep(name(number), io.BytesIO(take), '.wav', 'a.wav', {})
    before = {path: (recordings.ROOT / path).read_bytes() for path in files_under(recordings.ROOT)}
    for target in ('copyfileobj', '_write'):
        with monkeypatch.context() as patch:
            def full(*_):
                raise OSError(28, 'No space left on device')
            patch.setattr(recordings.shutil if target == 'copyfileobj' else recordings, target, full)
            with pytest.raises(OSError):
                recordings.keep(name(6), io.BytesIO(take), '.wav', 'a.wav', {})
        assert {path: (recordings.ROOT / path).read_bytes() for path in files_under(recordings.ROOT)} == before


KILLED = '''
import io, os, sys
from pathlib import Path
from backend.app.practice import recordings
recordings.ROOT = Path(sys.argv[1])
if sys.argv[2] == 'sound':
    recordings.shutil.copyfileobj = lambda source, output, *_: (output.write(b'half'), output.flush(), os._exit(9))
elif sys.argv[2] == 'record':
    recordings._write = lambda row: os._exit(9)
else:
    recordings._remove = lambda recording_id: os._exit(9)
recordings.keep(sys.argv[3], io.BytesIO(b'new sound'), '.wav', 'a.wav', {})
'''


@pytest.mark.parametrize('moment', ['sound', 'record', 'oldest'])
def test_a_server_killed_midway_leaves_no_half_recording(moment, tmp_path):
    for number in range(1, 6):
        recordings.keep(name(number), io.BytesIO(b'sound %d' % number), '.wav', 'a.wav', {})
    ended = subprocess.run([sys.executable, '-c', KILLED, str(recordings.ROOT), moment, name(6)], cwd=ROOT,
                           env={**os.environ, 'PYTHONPATH': str(ROOT)})
    assert ended.returncode == 9
    whole = [name(n) for n in range(5, 0, -1)]
    assert [row['id'] for row in recordings.listing()] == ([name(6)] if moment == 'oldest' else []) + whole
    recordings.sweep()  # the next start
    ids = {row['id'] for row in recordings.listing()}
    assert {Path(path).stem for path in files_under(recordings.ROOT)} == ids and set(whole) <= ids
    for number in range(1, 6):
        assert recordings.copy_out(name(number), tmp_path).read_bytes() == b'sound %d' % number
    recordings.keep(name(7), io.BytesIO(b'next'), '.wav', 'a.wav', {})
    assert len(recordings.listing()) == 5


def test_an_unreadable_record_is_not_listed_and_not_deleted():
    recordings.ROOT.mkdir(exist_ok=True)
    (recordings.ROOT / f'{name(1)}.json').write_text('{', encoding='utf-8')
    (recordings.ROOT / f'{name(1)}.wav').write_bytes(b'sound')
    recordings.sweep()
    assert recordings.listing() == [] and len(files_under(recordings.ROOT)) == 2
