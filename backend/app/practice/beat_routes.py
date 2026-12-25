import logging
import shutil
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from backend.app.api.routes import EXTENSIONS, MAX_BYTES
from backend.app.jobs import service as jobs
from backend.app.practice import beat_check, recordings

router = APIRouter(prefix='/api/beat-check')
logger = logging.getLogger(__name__)


def upload_size(stream):
    stream.seek(0, 2)
    size = stream.tell()
    stream.seek(0)
    return size


def copy_in(stream, destination):
    stream.seek(0)
    with destination.open('wb') as output:
        shutil.copyfileobj(stream, output, 1024 * 1024)


def keep(recording_id, file, extension, settings):
    """Whether the recording is safely kept; the analysis goes on either way."""
    try:
        recordings.keep(recording_id, file.file, extension, file.filename or '', settings)
        return True
    except Exception:
        logger.exception('Could not keep the recording')
        return False


@router.post('', status_code=202)
async def upload(file: UploadFile | None = File(None),
                 target: float | None = Form(None, ge=20, le=400, allow_inf_nan=False),
                 beats_per_bar: int = Form(4, ge=1, le=12),
                 beat_factor: float = Form(1),
                 count_in: Literal['auto', 'played', 'count'] = Form('auto'),
                 near_target: bool = Form(False),
                 with_band: bool = Form(False),
                 score_id: str | None = Form(None),
                 start_bar: int | None = Form(None, ge=1, le=10000),
                 title: str = Form('', max_length=240),
                 keep_recording: bool = Form(True),
                 recording_id: str | None = Form(None, pattern='^[0-9a-f]{32}$')):
    """Analyse an uploaded recording, or a kept one named by `recording_id` alone.

    A page that names its upload can send it again without it being kept twice.
    """
    try:
        if beat_factor not in (.5, 1, 2):
            raise HTTPException(422, 'beat_factor must be 0.5, 1 or 2')
        if file is None:
            if not recording_id:
                raise HTTPException(422, 'Send a file or a recording_id')
            try:
                extension = await run_in_threadpool(recordings.extension_of, recording_id)
            except FileNotFoundError:
                raise HTTPException(410, '녹음이 남아 있지 않아요')
        else:
            extension = Path(file.filename or '').suffix.lower()
            if extension not in EXTENSIONS:
                raise HTTPException(415, 'Unsupported audio extension')
            size = await run_in_threadpool(upload_size, file.file)
            if size > MAX_BYTES:
                raise HTTPException(413, 'File must be at most 128 MiB')
            if not size:
                raise HTTPException(422, 'File is empty')
        options = {'target': target, 'beats_per_bar': beats_per_bar, 'beat_factor': beat_factor,
                   'count_in': count_in, 'near_target': near_target, 'with_band': with_band,
                   'score_id': score_id, 'start_bar': start_bar}
        settings = {**options, 'title': title}
        # Kept before anything about the analysis can go wrong.
        kept = file is None
        if file is not None and keep_recording:
            recording_id = recording_id or recordings.new_id()
            kept = await run_in_threadpool(keep, recording_id, file, extension, settings)
        if score_id:
            try:
                beat_check.score_snapshot(score_id)
            except (OSError, ValueError, KeyError):
                raise HTTPException(404, '악보를 찾을 수 없어요')
        try:
            run_id, destination = beat_check.create(extension)
        except jobs.QueueFull as exc:
            raise HTTPException(429, str(exc), headers={'Retry-After': '10'})
        try:
            if file is None:
                try:
                    await run_in_threadpool(recordings.copy_out, recording_id, destination.parent)
                except FileNotFoundError:
                    raise HTTPException(410, '녹음이 남아 있지 않아요')
            else:
                await run_in_threadpool(copy_in, file.file, destination)
            if kept:
                try:
                    await run_in_threadpool(recordings.remember, recording_id, settings)
                except OSError:
                    logger.exception('Could not note the settings of a recording')
            beat_check.submit(run_id, destination, options)
        except BaseException:
            beat_check.discard(run_id)
            raise
        return {'id': run_id, 'status_url': f'/api/beat-check/{run_id}', 'recording_id': recording_id if kept else None}
    finally:
        if file is not None:
            await file.close()


@router.get('/{run_id}')
def status(run_id: str):
    try:
        return beat_check.read(run_id)
    except KeyError:
        raise HTTPException(404, '분석을 찾을 수 없어요')
