"""Practice runs live under jobs/{job_id}/practice/{pid}/ and share the job queue."""
from backend.app.jobs import service as jobs
from backend.app.state import ACTIVE, JOB_STATUSES, read_record
import json
import re
import uuid


RANGE_FIELDS = ('start_bar', 'end_bar', 'start_seconds', 'start_bpm')


class RevisionChanged(ValueError):
    pass


def _range(score, options):
    notation = score['notation']
    count = len(notation['bars']) if notation.get('bars') else notation['measure_count']
    start_bar, end_bar = options.get('start_bar') or 1, options.get('end_bar') or count
    if not 1 <= start_bar <= end_bar <= count:
        raise ValueError('연습 시작·끝 마디를 확인해 주세요')
    return dict(start_bar=start_bar, end_bar=end_bar, start_seconds=options.get('start_seconds'),
                start_bpm=options.get('start_bpm'))


def folder(job_id, practice_id):
    if not re.fullmatch(r'[0-9a-f]{32}', practice_id):
        raise FileNotFoundError('Practice not found')
    return jobs.folder(job_id) / 'practice' / practice_id


def read(job_id, practice_id):
    with jobs.LOCK:
        target = folder(job_id, practice_id)
        state = read_record(target / 'state.json', jobs.PRACTICE_FIELDS, statuses=JOB_STATUSES)
    if state['status'] == 'done':
        state['result'] = json.loads((target / 'result.json').read_text(encoding='utf-8'))
    return state


def update(job_id, practice_id, **values):
    with jobs.LOCK:
        path = folder(job_id, practice_id) / 'state.json'
        state = read_record(path, jobs.PRACTICE_FIELDS, statuses=JOB_STATUSES)
        state.update(values, updated_at=jobs.now())
        jobs.write_json(path, state)
        return state


def ensure_deletable(root):
    for path in root.glob('practice/*/state.json'):
        try:
            state = read_record(path, jobs.PRACTICE_FIELDS, statuses=JOB_STATUSES)
        except FileNotFoundError as exc:
            raise ValueError('읽을 수 없는 연주 점검 기록이 있어 삭제할 수 없어요') from exc
        if state['status'] in ACTIVE:
            raise ValueError('연주 점검이 끝난 뒤 삭제해 주세요')


def create(job_id, extension, **options):
    """Reserve a queue slot and a folder; returns (practice id, upload destination)."""
    with jobs.LOCK:
        state = jobs.read(job_id)
        revision = options.get('revision')
        if revision is not None and revision != state.get('revision'):
            raise RevisionChanged('악보가 바뀌었어요. 다시 불러와 주세요')
        reference = jobs.folder(job_id) / 'events.json'
        snapshot = reference.read_bytes()
        _range(json.loads(snapshot), options)
        if len(jobs.PENDING) >= jobs.MAX_PENDING:
            raise jobs.QueueFull('At most 4 uploads or analyses may be pending. Try again later.')
        practice_id = uuid.uuid4().hex
        target = folder(job_id, practice_id)
        target.mkdir(parents=True)
        if revision is not None:
            (target / 'reference.json').write_bytes(snapshot)
        jobs.write_json(target / 'state.json', {
            'id': practice_id, 'job_id': job_id, 'status': 'uploading', 'stage': 'uploading', 'progress': 0,
            'error': None, 'created_at': jobs.now(), 'updated_at': jobs.now(), **options})
        jobs.PENDING.add(practice_id)
        return practice_id, target / ('source' + extension)


def submit(job_id, practice_id, source):
    if jobs.EXECUTOR is None:
        raise RuntimeError('Job executor is not running')
    update(job_id, practice_id, status='queued', stage='queued', progress=5)
    jobs.EXECUTOR.submit(process, job_id, practice_id, source)


def process(job_id, practice_id, source):
    target = folder(job_id, practice_id)
    decoded = target / 'decoded.wav'
    try:
        from backend.app.pipeline.audio import decode
        from backend.app.pipeline.transcribe import transcribe
        from backend.app.practice.compare import compare
        update(job_id, practice_id, status='running', stage='decoding', progress=10)
        decode(source, decoded)
        update(job_id, practice_id, stage='transcribing', progress=30)
        performance = transcribe(decoded)
        state = update(job_id, practice_id, stage='comparing', progress=85)
        revision = state.get('revision')
        with jobs.LOCK:
            if revision is None:
                reference = jobs.folder(job_id) / 'events.json'
                revision = jobs.read(job_id).get('revision')
            else:
                reference = target / 'reference.json'
            score = json.loads(reference.read_bytes())
        region = _range(score, state)
        options = {'start_bpm': region['start_bpm']}
        if any(state.get(key) is not None for key in ('start_bar', 'end_bar', 'start_seconds')):
            options = region
        result = compare(score['events'], score['notation']['bpm'], performance['events'], **options)
        result['range'] = region
        result['duration'] = performance.get('duration')
        result['score_revision'] = revision
        jobs.write_json(target / 'result.json', result)
        update(job_id, practice_id, status='done', stage='done', progress=100)
    except Exception as exc:
        message = re.sub(r'https?://\S+', '[remote resource]', str(exc))[:400]
        try:
            update(job_id, practice_id, status='failed', error=f'{type(exc).__name__}: {message}')
        except Exception:
            pass
    finally:
        for leftover in (source, decoded):
            try:
                leftover.unlink(missing_ok=True)
            except OSError:
                pass
        jobs.release(practice_id)
