"""Practice runs live under jobs/{job_id}/practice/{pid}/ and share the job queue."""
from backend.app.jobs import service as jobs
from backend.app.practice import log
from backend.app.practice.report import build_report
from backend.app.state import ACTIVE, JOB_STATUSES, read_record
import json
import logging
import re
import uuid


RANGE_FIELDS = ('start_bar', 'end_bar', 'start_seconds', 'start_bpm')


class RevisionChanged(ValueError):
    pass


class UploadNotAccepted(ValueError):
    pass


def _range(score, options):
    notation = score['notation']
    count = len(notation['bars']) if notation.get('bars') else notation['measure_count']
    start_bar, end_bar = options.get('start_bar') or 1, options.get('end_bar') or count
    if not 1 <= start_bar <= end_bar <= count:
        raise ValueError('연습 시작·끝 마디를 확인해 주세요')
    return dict(start_bar=start_bar, end_bar=end_bar, start_seconds=options.get('start_seconds'),
                start_bpm=options.get('start_bpm'))


def _with_bars(raw, xml):
    score = json.loads(raw)
    notation = score['notation']
    if not notation.get('bars'):
        if xml is not None:
            from backend.app.practice.file_alignment import with_bar_lengths
            with_bar_lengths(score, xml)
        if not notation.get('bars'):
            beats, unit = map(int, notation.get('time_signature', '4/4').split('/'))
            notation['bars'] = [dict(ticks=beats * 16 / unit, bpm=notation['bpm'])] * notation['measure_count']
    return score


def _read_pair(target, pinned=False):
    events, xml = ('reference.json', 'reference.musicxml') if pinned else ('events.json', 'score.musicxml')
    xml_path = target / xml
    return (target / events).read_bytes(), xml_path.read_bytes() if xml_path.is_file() else None


def folder(job_id, practice_id):
    if not re.fullmatch(r'[0-9a-f]{32}', practice_id):
        raise FileNotFoundError('Practice not found')
    return jobs.folder(job_id) / 'practice' / practice_id


def read(job_id, practice_id):
    with jobs.LOCK:
        target = folder(job_id, practice_id)
        state = read_record(target / 'state.json', jobs.PRACTICE_FIELDS, statuses=JOB_STATUSES)
    if state['status'] == 'done':
        result = json.loads((target / 'result.json').read_text(encoding='utf-8'))
        if 'report' not in result:
            score = None
            with jobs.LOCK:
                if (target / 'reference.json').is_file():
                    score = _with_bars(*_read_pair(target, pinned=True))
                elif jobs.read(job_id).get('revision') == result.get('score_revision'):
                    score = _with_bars(*_read_pair(jobs.folder(job_id)))
            # After an edit, the archived range is the only evidence of the old chart.
            whole = None if score or state.get('end_bar') is None else False
            result['report'] = build_report(result, score=score, whole_score=whole)
        state['result'] = result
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


def create(job_id, extension, request_id=None, metadata=None, **options):
    """Reserve a queue slot and a folder; returns (practice id, upload destination)."""
    with jobs.LOCK:
        state = jobs.read(job_id)
        practice_id = request_id or uuid.uuid4().hex
        target = folder(job_id, practice_id)
        if target.exists():
            saved = read_record(target / 'state.json', jobs.PRACTICE_FIELDS, statuses=JOB_STATUSES)
            if saved['stage'] == 'uploading' and saved['status'] == 'failed':
                raise UploadNotAccepted('녹음 접수가 끝나지 않았어요. 다시 보내 주세요')
            return practice_id, None
        revision = options.get('revision')
        if revision is not None and revision != state.get('revision'):
            raise RevisionChanged('악보가 바뀌었어요. 다시 불러와 주세요')
        snapshot, xml = _read_pair(jobs.folder(job_id))
        _range(_with_bars(snapshot, xml), options)
        if len(jobs.PENDING) >= jobs.MAX_PENDING:
            raise jobs.QueueFull('At most 4 uploads or analyses may be pending. Try again later.')
        target.mkdir(parents=True)
        if revision is not None:
            (target / 'reference.json').write_bytes(snapshot)
            if xml is not None:
                (target / 'reference.musicxml').write_bytes(xml)
        new_state = {
            'id': practice_id, 'job_id': job_id, 'status': 'uploading', 'stage': 'uploading', 'progress': 0,
            'error': None, 'created_at': jobs.now(), 'updated_at': jobs.now(), **options}
        if metadata is not None:
            new_state.update(log=metadata, title=state.get('title') or '연주 점검')
        jobs.write_json(target / 'state.json', new_state)
        jobs.PENDING.add(target)
        return practice_id, target / ('source' + extension)


def submit(job_id, practice_id, source):
    if jobs.EXECUTOR is None:
        raise RuntimeError('Job executor is not running')
    update(job_id, practice_id, status='queued', stage='queued', progress=5)
    jobs.EXECUTOR.submit(process, job_id, practice_id, source)


def _transcribe_take(job_id, practice_id, source, target):
    decoded = target / 'decoded.wav'
    try:
        from backend.app.pipeline.audio import decode
        from backend.app.pipeline.transcribe import transcribe
        update(job_id, practice_id, status='running', stage='decoding', progress=10)
        decode(source, decoded)
        update(job_id, practice_id, stage='transcribing', progress=30)
        return transcribe(decoded)
    finally:
        cleanup_failed = False
        for leftover in (source, decoded):
            try:
                leftover.unlink(missing_ok=True)
            except OSError:
                logging.getLogger(__name__).exception('Could not remove practice copy')
                cleanup_failed = True
        if cleanup_failed:
            raise OSError('분석용 임시 파일을 지우지 못했어요.')


def process(job_id, practice_id, source):
    target = folder(job_id, practice_id)
    try:
        performance = _transcribe_take(job_id, practice_id, source, target)
        from backend.app.practice.compare import compare
        state = update(job_id, practice_id, stage='comparing', progress=85)
        revision = state.get('revision')
        with jobs.LOCK:
            if revision is None:
                raw, xml = _read_pair(jobs.folder(job_id))
                revision = jobs.read(job_id).get('revision')
            else:
                raw, xml = _read_pair(target, pinned=True)
        score = _with_bars(raw, xml)
        region = _range(score, state)
        options = {'start_bpm': region['start_bpm']}
        if any(state.get(key) is not None for key in ('start_bar', 'end_bar', 'start_seconds')):
            options = region
        result = compare(score['events'], score['notation']['bpm'], performance['events'],
                         bars=score['notation']['bars'], **options)
        result['range'] = region
        result['duration'] = performance.get('duration')
        result['score_revision'] = revision
        result['report'] = build_report(result, score=score)
        with jobs.LOCK:
            jobs.write_json(target / 'result.json', result)
            jobs.release(target)
            update(job_id, practice_id, status='done', stage='done', progress=100)
            if state.get('log') is not None:
                try:
                    log.record_practice(job_id, practice_id, state['title'], state['log'], result['report'])
                except Exception:
                    logging.getLogger(__name__).exception('Could not save completed practice log')
    except Exception as exc:
        message = re.sub(r'https?://\S+', '[remote resource]', str(exc))[:400]
        with jobs.LOCK:
            jobs.release(target)
            update(job_id, practice_id, status='failed', error=f'{type(exc).__name__}: {message}')
