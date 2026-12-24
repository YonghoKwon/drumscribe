"""ROUND-UX4: one meter per bar, one row per score, and uploads with a known owner."""
from copy import deepcopy
from fractions import Fraction
import hashlib
from io import BytesIO
import json
from pathlib import Path
import time
import xml.etree.ElementTree as ET

import mido
import pytest
from fastapi.testclient import TestClient

from backend.app.jobs import service as jobs
from backend.app.main import app
from backend.app.notation.midi import score_midi
from backend.app.pipeline import audio, beats, separate, transcribe
from backend.app.practice import log
from backend.app.scores import service as scores
from backend.app.scores.importer import read_pdf
from meter_pdf import meter_pdf

SONG = ['4/4'] * 24 + ['2/4'] + ['4/4'] * 45


@pytest.fixture
def client(tmp_path, monkeypatch):
    for module, name in ((jobs, 'JOBS'), (jobs, 'UPLOADS'), (scores, 'SCORES'), (log, 'LOGS')):
        monkeypatch.setattr(module, name, tmp_path / name.lower())
        (tmp_path / name.lower()).mkdir()
    for module in (separate, transcribe):
        monkeypatch.setattr(module, 'model', lambda: None)
    monkeypatch.setattr(audio, 'decode', lambda source, destination, **_: destination)
    with TestClient(app, base_url='http://127.0.0.1') as connection:
        yield connection


def settled(client, url):
    for _ in range(600):
        state = client.get(url).json()
        if state['status'] in ('ready', 'done', 'failed'):
            return state
        time.sleep(.02)
    raise AssertionError('still running')


def upload(client, tmp_path, meters, printed=None, name='곡'):
    pdf = meter_pdf(tmp_path / 'song.pdf', meters, printed=printed)
    response = client.post('/api/scores', files={'file': (name + '.pdf', pdf.read_bytes(), 'application/pdf')})
    state = settled(client, response.json()['status_url'])
    assert state['status'] == 'ready', state
    return state['id']


def saved(client, sid):
    return client.get(f'/api/scores/{sid}/score').json()


def edit(client, sid, status=200, **patch):
    revision = patch.pop('revision', None) or saved(client, sid)['state']['revision']
    response = client.post(f'/api/scores/{sid}/edit', json=dict(revision=revision, drop_overflow=False) | patch)
    assert response.status_code == status, response.text
    return response.json()


def files(sid):
    folder = scores.folder(sid) / f"revision-{scores.read(sid)['revision']}"
    return folder, json.loads((folder / 'events.json').read_text(encoding='utf-8')), ET.parse(folder / 'score.musicxml')


def written_meters(xml):
    meters, current = [], None
    for measure in xml.findall('part/measure'):
        if (node := measure.find('attributes/time')) is not None:
            current = f"{node.findtext('beats')}/{node.findtext('beat-type')}"
        meters.append(current)
    return meters


def put(client, tmp_path, data, title='곡'):
    sid, _ = scores.create(title)
    jobs.release(sid)
    scores.snapshot(sid, data, 'PDF 가져오기')
    return sid


# M1, M5: from the PDF to the graded take.

def test_single_two_four_bar_reaches_every_file(client, tmp_path):
    sid = upload(client, tmp_path, SONG, ['4/4'] * 70)
    before = saved(client, sid)
    assert before['state']['review_measures'] == [25]
    edit(client, sid, measure=25, time_signature='2/4', signature_scope='bar')
    after = saved(client, sid)
    assert after['score']['bars'][24]['review'] == [] and after['score']['bars'][24]['engraved']
    folder, payload, xml = files(sid)
    assert written_meters(xml) == SONG
    ticks = [b['ticks'] for b in payload['notation']['bars']]
    assert ticks == [8 if m == '2/4' else 16 for m in SONG] and sum(ticks) == 70 * 16 - 8
    midi = mido.MidiFile(file=BytesIO(score_midi(folder)))
    at, meters = 0, []
    for message in midi.tracks[0]:
        at += message.time
        if message.type == 'time_signature':
            meters.append((at / 960, f'{message.numerator}/{message.denominator}'))
    assert meters == [(0, '4/4'), (96, '2/4'), (98, '4/4')] and at / 960 == 70 * 4 - 2


@pytest.mark.parametrize('region', [{}, dict(start_bar=24, end_bar=27)])
@pytest.mark.parametrize('misread', [False, True])
def test_exact_playing_is_all_right_from_pdf_to_grade(client, tmp_path, monkeypatch, region, misread):
    sid = upload(client, tmp_path, SONG, ['4/4'] * 70 if misread else None)
    if misread:
        edit(client, sid, measure=25, time_signature='2/4', signature_scope='bar')
    assert [b['time_signature'] for b in saved(client, sid)['score']['bars']] == SONG
    state = client.post(f'/api/scores/{sid}/confirm', json=dict(revision=1 + misread)).json()
    job = state['practice_job_id']
    payload = client.get(f'/api/jobs/{job}/events.json').json()
    first = 23 * 16 if region else 0
    last = first + 16 * 3 + 8 if region else 10 ** 6
    assert min(e['grid_tick'] for e in payload['events'] if e['grid_tick'] >= 24 * 16 + 8) == 24 * 16 + 8
    take = [dict(onset=1 + (e['grid_tick'] - first) / 8, instrument=e['instrument'])
            for e in payload['events'] if first <= e['grid_tick'] < last]
    monkeypatch.setattr(transcribe, 'transcribe', lambda _: dict(events=take, duration=200))
    data = {**region, 'start_seconds': 1, 'start_bpm': 120} if region else {}
    started = client.post(f'/api/jobs/{job}/practice', data=data, files={'file': ('take.wav', b'x')}).json()
    result = settled(client, started['status_url'])
    assert result['status'] == 'done', result
    assert result['result']['report']['ok_ratio'] == 1
    assert result['result']['report']['counts'] == dict(ok=len(take), missed=0, early=0, late=0)


# M2, M3

def mixed_score(tmp_path):
    meters = ['4/4', '4/4', '3/4', '3/4', '6/8', '4/4', '4/4']
    data = read_pdf(meter_pdf(tmp_path / 'mixed.pdf', meters), retain_notation=True)
    data['bars'][0]['pickup_quarters'] = '1'
    data['bars'][0]['hits'] = [h for h in data['bars'][0]['hits'] if h['tick'] < 4]
    for i, bar in enumerate(data['bars']):
        bar['bpm'] = 120. if i < 3 else 90.
    return data


@pytest.mark.parametrize('scope,measure,meter,changed', [
    ('bar', 2, '2/4', [1]), ('bar', 5, '12/8', [4]), ('bar', 1, '3/4', [0]),
    ('until_change', 3, '4/4', [2, 3]), ('until_change', 1, '2/4', [0, 1]), ('until_change', 6, '6/8', [5, 6]),
    ('until_change', 7, '2/4', [6]), ('all', 4, '4/4', [2, 3, 4]), ('all', 4, '6/8', [0, 1, 2, 3, 5, 6])])
def test_scopes_touch_only_the_chosen_bars(client, tmp_path, scope, measure, meter, changed):
    data = mixed_score(tmp_path)
    sid = put(client, tmp_path, data)
    before = saved(client, sid)['score']['bars']
    edit(client, sid, measure=measure, time_signature=meter, signature_scope=scope, drop_overflow=True)
    after = saved(client, sid)['score']['bars']
    for i, (old, new) in enumerate(zip(before, after, strict=True)):
        if i not in changed:
            assert json.dumps(old) == json.dumps(new)
        else:
            assert new['time_signature'] == meter and new['bpm'] == old['bpm']
            assert new.get('pickup_quarters') == old.get('pickup_quarters')
    _, payload, xml = files(sid)
    assert written_meters(xml) == [b['time_signature'] for b in after]
    lengths = [Fraction(4) if i == 0 else Fraction(b['time_signature']) * 16 for i, b in enumerate(after)]
    assert [b['ticks'] for b in payload['notation']['bars']] == lengths
    assert [b['bpm'] for b in payload['notation']['bars']] == [b['bpm'] for b in after]


def test_overflow_is_listed_before_anything_is_dropped(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 4)
    original = saved(client, sid)['score']
    refused = edit(client, sid, 409, measure=2, time_signature='2/4', signature_scope='bar')['detail']
    assert refused['code'] == 'overflow'
    assert {(r['measure'], r['instrument']): r['count'] for r in refused['overflow']} == {
        (2, 'closed_hat'): 4, (2, 'kick'): 1, (2, 'snare'): 1}
    assert saved(client, sid)['score'] == original
    edit(client, sid, measure=2, time_signature='2/4', signature_scope='bar', drop_overflow=True)
    short = saved(client, sid)['score']['bars'][1]
    assert short['hits'] == [h for h in original['bars'][1]['hits'] if h['tick'] < 8] and not short['review']
    edit(client, sid, measure=2, time_signature='4/4', signature_scope='bar')
    assert saved(client, sid)['score']['bars'][1]['hits'] == short['hits']
    client.post(f'/api/scores/{sid}/restore', json=dict(revision=1))
    assert saved(client, sid)['score'] == original


def test_missed_return_to_four_four_is_repaired_in_one_request(client, tmp_path):
    sid = upload(client, tmp_path, SONG, ['4/4'] * 24 + ['2/4'] * 46)
    assert len(saved(client, sid)['state']['review_measures']) == 45
    # Other bars that are still wrong do not block an unrelated edit.
    edit(client, sid, measure=3, hits=[], reviewed=True)
    edit(client, sid, measure=26, time_signature='4/4', signature_scope='until_change')
    state = saved(client, sid)
    assert state['state']['review_measures'] == []
    assert [b['time_signature'] for b in state['score']['bars']] == SONG
    assert state['state']['history'][-1]['action'] == '26~70마디 박자 4/4'


def test_meter_that_still_disagrees_stays_flagged_with_the_new_numbers(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4', '2/4', '4/4'], ['4/4'] * 3)
    data = saved(client, sid)['score']
    data['bars'][1]['review'].append(dict(reason='괄호 한 쌍을 확인해 주세요'))
    sid = put(client, tmp_path, data)
    edit(client, sid, measure=2, time_signature='3/4', signature_scope='bar')
    first, other = saved(client, sid)['score']['bars'][1]['review']
    assert (first['actual'], first['expected']) == ('2', '3') and other['reason'].startswith('괄호')
    edit(client, sid, measure=2, time_signature='2/4', signature_scope='bar')
    bar = saved(client, sid)['score']['bars'][1]
    assert bar['review'] == [other] and bar['duration_valid']


def test_pickup_keeps_its_length_and_refuses_a_shorter_meter(client, tmp_path):
    data = mixed_score(tmp_path)
    data['bars'][0]['pickup_quarters'] = '3'
    sid = put(client, tmp_path, data)
    refused = edit(client, sid, 409, measure=1, time_signature='2/4', signature_scope='bar')['detail']
    assert refused['code'] == 'pickup' and '3박' in refused['message']
    hits = [dict(instrument='kick', tick=9)]
    edit(client, sid, measure=1, hits=hits, time_signature='6/8', signature_scope='bar')
    _, payload, xml = files(sid)
    assert payload['notation']['bars'][0]['ticks'] == 12
    notes = xml.find('part/measure').findall('note')
    assert sum(int(n.findtext('duration')) for n in notes if n.findtext('voice') == '1' and n.find('chord') is None) == 3 * 96


def test_added_bar_follows_the_bar_before_it(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4', '3/4', '2/4'])
    edit(client, sid, measure=2, operation='add')
    edit(client, sid, measure=4, operation='add')
    edit(client, sid, measure=0, operation='add')
    assert [b['time_signature'] for b in saved(client, sid)['score']['bars']] == ['4/4', '4/4', '3/4', '3/4', '2/4', '2/4']


def test_old_request_shape_keeps_its_meaning(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4', '2/4', '3/4'])
    url = f'/api/scores/{sid}/edit'
    refused = client.post(url, json=dict(revision=1, measure=1, time_signature='2/4'))
    assert refused.status_code == 409 and isinstance(refused.json()['detail'], str)
    assert client.post(url, json=dict(revision=1, measure=1, time_signature='4/4')).status_code == 200
    data = saved(client, sid)
    assert {b['time_signature'] for b in data['score']['bars']} == {'4/4'}
    assert data['state']['history'][-1]['action'] == '마디 수정'


def test_editing_one_cell_keeps_every_other_detail(client, tmp_path):
    data = read_pdf(meter_pdf(tmp_path / 'one.pdf', ['4/4'] * 2), retain_notation=True)
    hits = data['bars'][0]['hits']
    grace = dict(source_step=hits[0]['source_step'], source_head='0xe0a4', duration_quarters='1/8')
    hits[0].update(ghost=True, sticking='R', graces=[grace, grace], flam=True)
    hits[3].update(accent=True, articulations=['tenuto'], hat_marks=['+'])
    hits.append({**hits[-1], 'tick': 14 + 2 / 3, 'nominal_start': '11/3', 'tie_start': True})
    data['bars'][0]['tie_continuations'] = [{**hits[4], 'new_attack': False}]
    sid = put(client, tmp_path, data)
    before = saved(client, sid)['score']['bars'][0]
    known = ('instrument', 'tick', 'flam', 'ghost', 'accent', 'duration_quarters', 'tremolo_slashes')
    grid = [{k: h[k] for k in known if h.get(k) is not None} for h in before['hits']]
    # A crash on a printed chord keeps the engraving; one between two chords redraws the bar.
    for tick, engraved in ((0, True), (1, False), (3, False)):
        grid.append(dict(instrument='crash', tick=tick))
        edit(client, sid, measure=1, hits=grid)
        after = saved(client, sid)['score']['bars'][0]
        assert after['hits'][:len(before['hits'])] == before['hits']
        assert after['tie_continuations'] == before['tie_continuations']
        assert bool(after.get('engraved')) is engraved
    grid = [h for h in grid if h['instrument'] != 'crash']
    edit(client, sid, measure=1, hits=grid)
    assert saved(client, sid)['score']['bars'][0]['hits'] == before['hits']


def test_conflicting_window_and_scope_validation(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 2)
    edit(client, sid, measure=1, reviewed=True)
    assert edit(client, sid, 409, revision=1, measure=1, reviewed=True)['detail']['code'] == 'revision'
    edit(client, sid, 422, measure=1, time_signature='2/4', signature_scope='some')
    edit(client, sid, 409, measure=9, time_signature='2/4', signature_scope='bar')
    edit(client, sid, 409, time_signature='2/4', signature_scope='bar')
    assert saved(client, sid)['state']['revision'] == 2


def test_confirming_an_older_mixed_revision_completes_only_the_copy(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4', '2/4', '4/4'])
    path = scores.folder(sid) / 'revision-1/events.json'
    payload = json.loads(path.read_text(encoding='utf-8'))
    del payload['notation']['bars']
    path.write_text(json.dumps(payload), encoding='utf-8')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    job = client.post(f'/api/scores/{sid}/confirm', json=dict(revision=1)).json()['practice_job_id']
    copied = client.get(f'/api/jobs/{job}/events.json').json()['notation']
    assert [b['ticks'] for b in copied['bars']] == [16, 8, 16]
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest


# L1, L3, L4, L5

def practice_entry(job, ratio, date):
    entry = dict(id=hashlib.md5(date.encode()).hexdigest(), date=date, kind='practice', screen='live', job_id=job,
                 practice_id='c' * 32, title='곡', mode='mic', laps=1, first_bpm=100, last_bpm=100, silent_ratio=None,
                 start_bar=1, end_bar=4, last_played_bar=4, target_bpm=100, played_bpm=100, ok_ratio=ratio,
                 counts=dict(ok=9, missed=1, early=0, late=0), excluded_measures=0)
    path = log.LOGS / job / (entry['id'] + '.json')
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(entry), encoding='utf-8')
    return path


def confirm_again(client, sid, times):
    made = []
    for _ in range(times):
        state = edit(client, sid, measure=1, reviewed=True)
        made.append(client.post(f'/api/scores/{sid}/confirm', json=dict(revision=state['revision'])).json()['practice_job_id'])
    return made


def test_one_row_per_score_and_single_version_delete(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 4)
    made = confirm_again(client, sid, 3)
    listed = client.get('/api/practice-scores').json()
    assert [(r['id'], r['versions']) for r in listed] == [(made[-1], 3)]
    row, = client.get('/api/library').json()
    assert (row['id'], row['job_id'], row['status'], row['versions']) == (sid, made[-1], 'ready', 3)
    versions = client.get(f'/api/scores/{sid}/versions').json()
    assert [v['job_id'] for v in versions] == made[::-1] and [v['current'] for v in versions] == [True, False, False]
    assert all(client.get(f'/api/jobs/{j}/score.musicxml').status_code == 200 for j in made)
    kept = practice_entry(made[0], .9, '2026-12-24T01:00:00+00:00')
    assert client.post(f'/api/scores/{sid}/versions/{made[0]}/delete').status_code == 200
    assert client.get(f'/api/jobs/{made[0]}').status_code == 404 and kept.is_file()
    assert client.get(f'/api/jobs/{made[1]}').status_code == 200
    assert client.get('/api/library').json()[0]['last_practice']['ok_ratio'] == .9
    # Without its newest copy the score falls back to the one before.
    client.post(f'/api/scores/{sid}/versions/{made[2]}/delete')
    assert [r['id'] for r in client.get('/api/practice-scores').json()] == [made[1]]
    assert client.get('/api/library').json()[0]['status'] == 'changed'
    assert client.post(f'/api/scores/{sid}/versions/{made[1]}/delete').json()['practice_job_id'] is None
    assert client.get(f'/api/scores/{sid}').status_code == 200 and not client.get('/api/practice-scores').json()
    assert client.post(f"/api/scores/{sid}/versions/{'0' * 32}/delete").status_code == 404


def test_edit_after_confirm_is_changed_and_still_practisable(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 4)
    job, = confirm_again(client, sid, 1)
    edit(client, sid, measure=1, hits=[])
    row, = client.get('/api/library').json()
    assert (row['status'], row['job_id']) == ('changed', job)


def test_rename_everywhere_but_the_log_and_after_restart(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 4)
    job, = confirm_again(client, sid, 1)
    entry = practice_entry(job, .5, '2026-12-24T01:00:00+00:00')
    digest = entry.read_bytes()
    for bad in ('', '   ', '\n\t', '가' * 161):
        assert client.post(f'/api/scores/{sid}/rename', json=dict(title=bad)).status_code == 422
    for title in ('가' * 160, ' AC/DC <b>"곡"</b> & 🥁 v1.2 ', '새 이름'):
        assert client.post(f'/api/scores/{sid}/rename', json=dict(title=title)).json()['title'] == title.strip()
        assert client.get('/api/practice-scores').json()[0]['title'] == title.strip()
        assert client.get('/api/library').json()[0]['title'] == title.strip()
        assert client.get(f'/api/jobs/{job}/midi').status_code == 200
    client.post(f'/api/scores/{sid}/rename', json=dict(title='곡 v1.2'))
    assert '%20v1.2.mid' in client.get(f'/api/jobs/{job}/midi').headers['content-disposition']
    assert client.post(f'/api/jobs/{job}/rename', json=dict(title='x')).status_code == 409
    assert entry.read_bytes() == digest
    scores.recover(); jobs.stop(); jobs.start()
    assert client.get(f'/api/scores/{sid}').json()['title'] == '곡 v1.2'


def test_broken_files_stay_and_do_not_hide_the_list(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 4)
    broken = []
    for root in (scores.SCORES, jobs.JOBS):
        for i, content in enumerate((b'{', b'', b'[]', b'{"id":"x","status":"done"')):
            path = root / (str(i) * 32) / 'state.json'
            path.parent.mkdir()
            path.write_bytes(content)
            broken.append((path, content))
    other = scores.SCORES / ('e' * 32)
    other.mkdir()
    jobs.write_json(other / 'state.json', dict(id='e' * 32, status='ready', updated_at=jobs.now(), revision=3))
    rows = {r['id']: r['status'] for r in client.get('/api/library').json()}
    assert rows == {sid: 'ready', 'e' * 32: 'failed'}
    assert all(path.read_bytes() == content for path, content in broken)


def test_deleting_a_score_keeps_its_numbers_and_unreadable_results_block_it(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 4)
    made = confirm_again(client, sid, 2)
    entry = practice_entry(made[0], .75, '2026-12-24T01:00:00+00:00')
    bad = jobs.folder(made[1]) / 'practice' / ('d' * 32) / 'state.json'
    bad.parent.mkdir(parents=True)
    bad.write_bytes(b'{')
    refused = client.post(f'/api/scores/{sid}/delete')
    assert refused.status_code == 409 and '읽을 수 없는 파일' in refused.json()['detail'] and bad.read_bytes() == b'{'
    assert all(client.get(f'/api/jobs/{j}').status_code == 200 for j in made)
    bad.unlink()
    assert client.post(f'/api/scores/{sid}/delete').status_code == 200
    assert all(client.get(f'/api/jobs/{j}').status_code == 404 for j in made) and entry.is_file()
    assert client.get('/api/practice-log').json()[0]['ok_ratio'] == .75
    assert client.get('/api/library').json() == []


def test_failed_pdf_can_be_read_again_and_restart_offers_it(client, tmp_path, monkeypatch):
    response = client.post('/api/scores', files={'file': ('x.pdf', b'%PDF-broken', 'application/pdf')})
    base = response.json()['status_url']
    assert settled(client, base)['status'] == 'failed'
    row, = client.get('/api/library').json()
    assert row['status'] == 'failed' and row['retry']
    (scores.folder(row['id']) / 'source.pdf').write_bytes(meter_pdf(tmp_path / 'ok.pdf', ['4/4'] * 2).read_bytes())
    scores.update(row['id'], status='running')
    scores.recover()
    assert client.get('/api/library').json()[0]['retry']
    assert client.post(base + '/retry').status_code == 202
    state = settled(client, base)
    assert state['status'] == 'ready' and not state['error']
    assert client.post(base + '/retry').status_code == 409
    assert client.get(base + '/assets/page-1-large.png').status_code == 200


# L2

def test_uploaded_recording_is_removed_only_when_it_is_no_longer_needed(client, monkeypatch):
    stray = jobs.UPLOADS / ('f' * 32 + '.wav')
    stray.write_bytes(b'nobody knows whose')
    older = 'a' * 32
    (jobs.JOBS / older).mkdir()
    jobs.write_json(jobs.JOBS / older / 'state.json', dict(id=older, status='failed', created_at='2026-01-01T00:00:00+00:00'))
    (jobs.UPLOADS / (older + '.wav')).write_bytes(b'made before owners were recorded')
    before = {p.name: p.read_bytes() for p in jobs.UPLOADS.iterdir()}
    originals = lambda: {p.name for p in jobs.UPLOADS.iterdir()} - set(before)
    working = [False]

    def listen(_):
        if not working[0]:
            raise RuntimeError('out of memory')
        return dict(events=[dict(onset=i / 2, instrument='kick', velocity=90) for i in range(16)], duration=9)

    monkeypatch.setattr(transcribe, 'transcribe', listen)
    monkeypatch.setattr(beats, 'track', lambda *_: dict(bpm=120, first_beat=0, tracker='test', manual_first_beat=False))
    upload = lambda: client.post('/api/jobs', data=dict(mode='drums'), files={'file': ('합주.wav', b'RIFF')}).json()['id']

    job = upload()
    assert settled(client, f'/api/jobs/{job}')['status'] == 'failed'
    assert originals() == {job + '.wav'}
    jobs.stop(); jobs.start()  # restart
    assert originals() == {job + '.wav'}
    assert {r['id']: r['retry'] for r in client.get('/api/library').json()} == {job: True, older: False}
    working[0] = True
    assert client.post(f'/api/jobs/{job}/retry').status_code == 202
    assert settled(client, f'/api/jobs/{job}')['status'] == 'done'
    for _ in range(100):
        if not originals():
            break
        time.sleep(.01)
    assert originals() == set()
    assert client.post(f'/api/jobs/{job}/retry').status_code == 409
    assert client.post(f'/api/jobs/{job}/rename', json=dict(title='새 합주')).json()['title'] == '새 합주'

    working[0] = False
    failed = upload()
    settled(client, f'/api/jobs/{failed}')
    assert client.post(f'/api/jobs/{failed}/delete').status_code == 200 and originals() == set()
    assert client.post(f'/api/jobs/{older}/retry').status_code == 409
    assert client.post(f'/api/jobs/{older}/delete').status_code == 200

    # A restart in the middle: a half upload goes, a complete one can be tried again.
    half, half_path = jobs.create('drums', '.wav'); half_path.write_bytes(b'RI')
    whole, whole_path = jobs.create('drums', '.wav'); whole_path.write_bytes(b'RIFF')
    jobs.update(whole, status='running')
    finished, finished_path = jobs.create('drums', '.wav'); finished_path.write_bytes(b'RIFF')
    jobs.update(finished, status='done')
    for name in (half, whole, finished):
        jobs.release(name)
    jobs.stop(); jobs.start()
    assert originals() == {whole + '.wav'} and jobs.can_retry(jobs.read(whole))
    assert {p.name: p.read_bytes() for p in jobs.UPLOADS.iterdir() if p.name in before} == before


def test_a_state_file_cannot_point_at_another_upload(client):
    victim = jobs.UPLOADS / ('f' * 32 + '.wav')
    victim.write_bytes(b'keep')
    job, path = jobs.create('drums', '.wav')
    jobs.release(job)
    for name in (victim.name, '../uploads/' + victim.name, job + '.wav/../' + victim.name):
        jobs.update(job, status='done', source=name)
        jobs.discard_source(job)
        assert victim.read_bytes() == b'keep'


# H2, H3

def test_library_order_counts_and_last_ratio(client, tmp_path):
    data = read_pdf(meter_pdf(tmp_path / 'a.pdf', ['4/4', '2/4', '4/4'], printed=['4/4'] * 3), retain_notation=True)
    first = put(client, tmp_path, deepcopy(data), '첫째')
    asked = deepcopy(data)
    asked['bars'][1]['review'] = [dict(reason='묻기', question='kit')]
    asked['questions'] = [dict(id='kit', prompt='묻기', choices=['ride', 'closed_hat'], default='ride', answer=None)]
    second = put(client, tmp_path, asked, '둘째')
    rows = client.get('/api/library').json()
    assert [r['id'] for r in rows] == [second, first]
    assert [(r['status'], r['review_count'], r['question_count']) for r in rows] == [('review', 0, 1), ('review', 1, 0)]
    job = client.post(f'/api/scores/{first}/confirm', json=dict(revision=1)).json()['practice_job_id']
    practice_entry(job, .912, '2027-01-01T00:00:00+00:00')
    practice_entry(job, .5, '2026-01-01T00:00:00+00:00')
    client.post('/api/practice-log', json=dict(screen='live', title='둘째', target_bpm=120, ok_ratio=.3, mean_ms=0,
                                              hits=20, tempo_start=120, tempo_end=120))
    rows = client.get('/api/library').json()
    assert [r['id'] for r in rows] == [first, second]
    assert rows[0]['last_practice'] == dict(date='2027-01-01T00:00:00+00:00', ok_ratio=.912)
    assert rows[1]['last_practice'] is None


# Review fixes: many bars with one shared reason

SHAPE = '읽지 못한 윤곽 도형을 확인해 주세요'


def flagged_score(client, tmp_path):
    sid = upload(client, tmp_path, ['4/4'] * 12)
    data = scores.score(sid)
    for i in range(8):
        data['bars'][i]['review'] = [dict(reason=SHAPE, xy=[1, 2])]
    data['bars'][1]['review'].append(dict(reason=SHAPE))
    data['bars'][2]['review'].append(dict(reason='괄호 한 쌍을 확인해 주세요'))
    data['bars'][8]['review'] = [dict(reason='음길이 합이 박자표와 달라요', actual='2')]
    data['bars'][3].update(scan_geometry=True, review=[dict(reason=scores.SCAN_REASON), dict(reason=SHAPE)])
    data['bars'][4]['hits'][0].update(ghost=True, articulations=['tenuto'])
    scores.snapshot(sid, data, '준비')
    return sid


def test_passing_one_shared_reason_is_one_save_and_changes_nothing_else(client, tmp_path):
    sid = flagged_score(client, tmp_path)
    before = saved(client, sid)
    folder, events, _ = files(sid)
    xml = (folder / 'score.musicxml').read_bytes()
    chosen = [1, 2, 4, 5, 6, 7, 8]
    state = edit(client, sid, pass_measures=chosen)
    after = saved(client, sid)
    assert state['revision'] == before['state']['revision'] + 1
    assert [h['action'] for h in state['history']][len(before['state']['history']):] == ['같은 이유 7마디 넘김']
    expected = deepcopy(before['score'])
    for n in chosen:
        expected['bars'][n - 1]['review'] = [r for r in expected['bars'][n - 1]['review'] if r['reason'] != SHAPE]
    assert after['score'] == expected
    folder, now, _ = files(sid)
    assert now == events and (folder / 'score.musicxml').read_bytes() == xml
    assert client.get('/api/library').json()[0]['review_count'] == 2
    client.post(f'/api/scores/{sid}/restore', json=dict(revision=before['state']['revision']))
    assert saved(client, sid)['score'] == before['score']


@pytest.mark.parametrize('chosen', [[1, 2, 3], [1, 9], [9], [1, 10], [10], [1, 13]])
def test_other_reasons_are_never_passed_in_bulk(client, tmp_path, chosen):
    sid = flagged_score(client, tmp_path)
    before = saved(client, sid)
    edit(client, sid, status=409, pass_measures=chosen)
    assert saved(client, sid) == before


def test_bulk_pass_refuses_a_stale_screen_and_mixed_requests(client, tmp_path):
    sid = flagged_score(client, tmp_path)
    before = saved(client, sid)
    revision = before['state']['revision']
    assert edit(client, sid, status=409, revision=revision - 1, pass_measures=[1])['detail']['code'] == 'revision'
    for extra in (dict(bpm=90), dict(measure=1, reviewed=True), dict(measure=1, hits=[]), dict(operation='delete', measure=1)):
        edit(client, sid, status=422, pass_measures=[1], **extra)
    for wrong in ([], [0], ['a']):
        edit(client, sid, status=422, pass_measures=wrong)
    assert saved(client, sid) == before


def test_screen_and_server_keep_the_same_reasons_apart():
    source = (Path(__file__).parents[1] / 'frontend/score-edit.mjs').read_text(encoding='utf-8')
    assert f'export const ALONE=/{scores.ALONE.pattern}/;' in source
    for reason in ('음길이 합이 박자표와 달라요', '두 성부의 길이가 달라요', '빠르기를 읽지 못했어요. BPM을 확인해 주세요',
                   '두 성부의 음표 열과 타격 시점이 달라요', '꾸밈음의 빗금과 음가를 확인해 주세요', '박자표와 성부 길이를 대조해 주세요'):
        assert scores.ALONE.search(reason)
    assert not scores.ALONE.search(SHAPE)
