"""Practice runs live under jobs/{job_id}/practice/{pid}/ and share the job queue."""
from backend.app.jobs import service as jobs
import json
import re
import uuid


def folder(job_id, practice_id):
    if not re.fullmatch(r'[0-9a-f]{32}', practice_id):
        raise FileNotFoundError('Practice not found')
    return jobs.folder(job_id) / 'practice' / practice_id


def read(job_id, practice_id):
    with jobs.LOCK:
        target = folder(job_id, practice_id)
        state = json.loads((target / 'state.json').read_text(encoding='utf-8'))
    if state['status'] == 'done':
        state['result'] = json.loads((target / 'result.json').read_text(encoding='utf-8'))
    return state


def update(job_id, practice_id, **values):
    with jobs.LOCK:
        path = folder(job_id, practice_id) / 'state.json'
        state = json.loads(path.read_text(encoding='utf-8'))
        state.update(values, updated_at=jobs.now())
        jobs.write_json(path, state)
        return state


def create(job_id, extension):
    """Reserve a queue slot and a folder; returns (practice id, upload destination)."""
    with jobs.LOCK:
        if len(jobs.PENDING) >= jobs.MAX_PENDING:
            raise jobs.QueueFull('At most 4 uploads or analyses may be pending. Try again later.')
        practice_id = uuid.uuid4().hex
        target = folder(job_id, practice_id)
        target.mkdir(parents=True)
        jobs.write_json(target / 'state.json', {
            'id': practice_id, 'job_id': job_id, 'status': 'uploading', 'stage': 'uploading', 'progress': 0,
            'error': None, 'created_at': jobs.now(), 'updated_at': jobs.now()})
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
        update(job_id, practice_id, stage='comparing', progress=85)
        # Read the score at comparison time so a re-gridded score is the one graded.
        with jobs.LOCK:
            score = json.loads((jobs.folder(job_id) / 'events.json').read_text(encoding='utf-8'))
            revision = jobs.read(job_id).get('revision')
        result = compare(score['events'], score['notation']['bpm'], performance['events'])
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
