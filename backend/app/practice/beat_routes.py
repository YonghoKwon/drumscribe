from pathlib import Path
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from backend.app.api.routes import EXTENSIONS, MAX_BYTES
from backend.app.jobs import service as jobs
from backend.app.practice import beat_check

router = APIRouter(prefix='/api/beat-check')


@router.post('', status_code=202)
async def upload(file: UploadFile = File(...),
                 target: float | None = Form(None, ge=20, le=400, allow_inf_nan=False),
                 beats_per_bar: int = Form(4, ge=1, le=12),
                 beat_factor: float = Form(1),
                 count_in: Literal['auto', 'played', 'count'] = Form('auto'),
                 near_target: bool = Form(False),
                 score_id: str | None = Form(None),
                 start_bar: int | None = Form(None, ge=1, le=10000)):
    try:
        if beat_factor not in (.5, 1, 2):
            raise HTTPException(422, 'beat_factor must be 0.5, 1 or 2')
        extension = Path(file.filename or '').suffix.lower()
        if extension not in EXTENSIONS:
            raise HTTPException(415, 'Unsupported audio extension')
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
            length = 0
            with destination.open('wb') as output:
                while data := await file.read(1024 * 1024):
                    length += len(data)
                    if length > MAX_BYTES:
                        raise HTTPException(413, 'File must be at most 128 MiB')
                    output.write(data)
            if length == 0:
                raise HTTPException(422, 'File is empty')
            beat_check.submit(run_id, destination, {
                'target': target, 'beats_per_bar': beats_per_bar, 'beat_factor': beat_factor,
                'count_in': count_in, 'near_target': near_target, 'score_id': score_id,
                'start_bar': start_bar})
        except BaseException:
            beat_check.discard(run_id)
            raise
        return {'id': run_id, 'status_url': f'/api/beat-check/{run_id}'}
    finally:
        await file.close()


@router.get('/{run_id}')
def status(run_id: str):
    try:
        return beat_check.read(run_id)
    except KeyError:
        raise HTTPException(404, '분석을 찾을 수 없어요')
