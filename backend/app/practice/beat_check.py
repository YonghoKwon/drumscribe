"""Tempo check of one recording.

Uses the shared job executor and pending limit. The analysis works on its own
copy in var/tmp, gone when it ends, and results live in memory. The recording
itself is kept apart from this, by `recordings`.
"""
import json
import logging
import re
import shutil
import uuid

from backend.app import runtime
from backend.app.jobs import service as jobs

KEEP = 20  # finished results held for polling
DRUMS_HEARD = .003  # share of the separated sound; bands without drums leave at most .0005, drums 18 dB under a band .012
RUNS = {}


class SeparationFailed(Exception):
    """Said to the player as it is."""


def root():
    return runtime.VAR / 'tmp' / 'beat-check'


def sweep():
    """Recordings left behind by a stopped server."""
    shutil.rmtree(root(), ignore_errors=True)


def read(run_id):
    with jobs.LOCK:
        return dict(RUNS[run_id])


def update(run_id, **values):
    with jobs.LOCK:
        RUNS[run_id].update(values)


def create(extension):
    """Reserve a queue slot; returns (run id, upload destination)."""
    with jobs.LOCK:
        if len(jobs.PENDING) >= jobs.MAX_PENDING:
            raise jobs.QueueFull('At most 4 uploads or analyses may be pending. Try again later.')
        run_id = uuid.uuid4().hex
        folder = root() / run_id
        folder.mkdir(parents=True)
        finished = [key for key, run in RUNS.items() if run['status'] in ('done', 'failed')]
        for key in finished[:max(0, len(finished) - KEEP + 1)]:
            del RUNS[key]
        RUNS[run_id] = {'id': run_id, 'status': 'uploading', 'stage': 'uploading', 'error': None, 'result': None}
        jobs.PENDING.add(run_id)
        return run_id, folder / ('source' + extension)


def discard(run_id):
    """Forget an upload that was not accepted."""
    with jobs.LOCK:
        RUNS.pop(run_id, None)
        jobs.release(run_id)
    shutil.rmtree(root() / run_id, ignore_errors=True)


def score_snapshot(score_id):
    """(score, title, revision) of a finished score job, read only."""
    from backend.app.practice.file_alignment import with_bar_lengths
    if not re.fullmatch('[0-9a-f]{32}', score_id):
        raise FileNotFoundError(score_id)
    with jobs.LOCK:
        state = jobs.read(score_id)
        if state['status'] != 'done':
            raise FileNotFoundError(score_id)
        folder = jobs.folder(score_id)
        score = json.loads((folder / 'events.json').read_text(encoding='utf-8'))
        xml = (folder / 'score.musicxml').read_bytes()
    return with_bar_lengths(score, xml), state.get('title') or '', state.get('revision')


def submit(run_id, source, options):
    if jobs.EXECUTOR is None:
        raise RuntimeError('Job executor is not running')
    update(run_id, status='queued', stage='queued')
    jobs.EXECUTOR.submit(process, run_id, source, options)


def drums_only(source, decoded):
    """The drums of a recording with a band in it, on the timeline of the recording."""
    from backend.app.pipeline.audio import decode
    from backend.app.pipeline.separate import separate
    decode(source, decoded, channels=2, rate=44100)
    try:
        drums, evidence = separate(decoded, decoded.parent / 'separated', return_evidence=True)
    except Exception as exc:
        logging.getLogger(__name__).exception('Separation failed')
        full = isinstance(exc, MemoryError) or 'out of memory' in str(exc).lower()
        raise SeparationFailed('메모리가 모자라 드럼 소리를 골라내지 못했어요. 잠시 뒤 다시 해 보세요.' if full else
                               '드럼 소리를 골라내지 못했어요.') from exc
    energies = evidence['stem_energies']
    if energies['drums'] < DRUMS_HEARD * sum(energies.values()):
        raise SeparationFailed('드럼 소리가 거의 들리지 않아요.')
    return drums


def analyse(source, decoded, options, stage=lambda name: None):
    import soundfile as sf
    from backend.app.pipeline.audio import decode
    from backend.app.practice import take
    if options.get('with_band'):
        stage('separating')
        decoded = drums_only(source, decoded)
        stage('analysing')
    else:
        decode(source, decoded, channels=1, rate=44100)
    audio, sr = sf.read(decoded, dtype='float32')
    score = score_snapshot(options['score_id']) if options.get('score_id') else None
    return take.analyse(audio, sr, options, score)


def process(run_id, source, options):
    result = None
    message = '분석하지 못했어요'
    try:
        update(run_id, status='running', stage='analysing')
        result = analyse(source, source.parent / 'decoded.wav', options,
                         stage=lambda name: update(run_id, stage=name))
        message = None
    except Exception as exc:
        logging.getLogger(__name__).exception('Tempo check failed')
        message = str(exc) if isinstance(exc, SeparationFailed) else \
            '파일 소리를 읽지 못했어요' if isinstance(exc, ValueError) else '분석하지 못했어요'
    finally:
        try:
            shutil.rmtree(source.parent)
        except OSError:
            logging.getLogger(__name__).exception('Could not remove tempo check copy')
            message = '분석용 임시 파일을 지우지 못했어요.'
        with jobs.LOCK:
            jobs.release(run_id)
            if message is None:
                update(run_id, status='done', stage='done', result=result)
            else:
                update(run_id, status='failed', stage='failed', error=message)
