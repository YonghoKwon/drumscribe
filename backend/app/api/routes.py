from pathlib import Path
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from urllib.parse import quote
from fastapi.responses import FileResponse, Response
from backend.app.notation.midi import score_midi
from pydantic import BaseModel, Field, ConfigDict
from backend.app.jobs import service
from backend.app.practice import service as practice

router = APIRouter(prefix='/api')
MAX_BYTES = 128*1024*1024
EXTENSIONS = {'.wav','.mp3','.m4a','.mp4','.flac','.ogg','.aac','.webm'}


def state_or_404(job_id):
    try:
        return service.read(job_id)
    except (FileNotFoundError,ValueError):
        raise HTTPException(404,'Job not found')


@router.post('/jobs',status_code=202)
async def upload(file: UploadFile=File(...),mode: str=Form('auto')):
    if mode not in ('auto','drums','band'):
        await file.close()
        raise HTTPException(422,'mode must be auto, drums or band')
    extension = Path(file.filename or '').suffix.lower()
    if extension not in EXTENSIONS:
        await file.close()
        raise HTTPException(415,'Unsupported audio extension')
    try:
        job_id, destination = service.create(mode,extension,file.filename)
    except service.QueueFull as exc:
        await file.close()
        raise HTTPException(429, str(exc), headers={'Retry-After': '10'})
    try:
        length = 0
        with destination.open('wb') as output:
            while data := await file.read(1024*1024):
                length += len(data)
                if length > MAX_BYTES:
                    raise HTTPException(413,'File must be at most 128 MiB')
                output.write(data)
        if length==0:
            raise HTTPException(422,'File is empty')
        service.submit(job_id,destination)
        return {'id':job_id,'status_url':f'/api/jobs/{job_id}'}
    except BaseException:
        destination.unlink(missing_ok=True)
        service.update(job_id,status='failed',error='Upload was not accepted')
        service.release(job_id)
        raise
    finally:
        await file.close()


@router.get('/jobs/{job_id}')
def status(job_id: str):
    return state_or_404(job_id)


@router.get('/jobs/{job_id}/{artifact}')
def artifact(job_id: str, artifact: str):
    state = state_or_404(job_id)
    if state['status']!='done':
        raise HTTPException(409,'Job is not complete')
    if artifact == 'midi':
        title = (Path(state['title']).stem if state.get('title')
                 else state.get('created_at', '')[:16].replace('T', ' ').replace(':', '-') + ' 채보')
        with service.LOCK:
            data = score_midi(service.folder(job_id))
        name = quote(f'{title}.mid', safe='')
        return Response(data, media_type='audio/midi',
                        headers={'Content-Disposition': f"attachment; filename*=UTF-8''{name}",
                                 'Cache-Control': 'no-store'})
    if artifact not in ('score.musicxml','events.json'):
        raise HTTPException(404,'Result not found')
    return FileResponse(service.folder(job_id)/artifact,
                        media_type='application/vnd.recordare.musicxml+xml' if artifact.endswith('musicxml') else 'application/json',
                        filename=f'drumscribe-{job_id}-{artifact}',headers={'Cache-Control':'no-store'})


@router.get('/jobs/{job_id}/audio/{which}')
def audio(job_id: str, which: str):
    state = state_or_404(job_id)
    if state['status']!='done':
        raise HTTPException(409,'Job is not complete')
    try:
        path = service.listen(job_id,which)
    except FileNotFoundError:
        raise HTTPException(404,'Audio not found')
    except ValueError as exc:
        raise HTTPException(500,str(exc))
    # FileResponse answers Range requests, which Safari requires for seeking.
    return FileResponse(path,media_type='audio/mp4',headers={'Cache-Control':'private, max-age=3600'})


@router.post('/jobs/{job_id}/practice',status_code=202)
async def practice_upload(job_id: str, file: UploadFile=File(...)):
    try:
        state = state_or_404(job_id)
        if state['status']!='done':
            raise HTTPException(409,'Job is not complete')
        extension = Path(file.filename or '').suffix.lower()
        if extension not in EXTENSIONS:
            raise HTTPException(415,'Unsupported audio extension')
        try:
            practice_id, destination = practice.create(job_id,extension)
        except service.QueueFull as exc:
            raise HTTPException(429, str(exc), headers={'Retry-After': '10'})
    except BaseException:
        await file.close()
        raise
    try:
        length = 0
        with destination.open('wb') as output:
            while data := await file.read(1024*1024):
                length += len(data)
                if length > MAX_BYTES:
                    raise HTTPException(413,'File must be at most 128 MiB')
                output.write(data)
        if length==0:
            raise HTTPException(422,'File is empty')
        practice.submit(job_id,practice_id,destination)
        return {'id':practice_id,'status_url':f'/api/jobs/{job_id}/practice/{practice_id}'}
    except BaseException:
        destination.unlink(missing_ok=True)
        practice.update(job_id,practice_id,status='failed',error='Upload was not accepted')
        service.release(practice_id)
        raise
    finally:
        await file.close()


@router.get('/jobs/{job_id}/practice/{practice_id}')
def practice_status(job_id: str, practice_id: str):
    state_or_404(job_id)
    try:
        return practice.read(job_id,practice_id)
    except (FileNotFoundError,ValueError):
        raise HTTPException(404,'Practice not found')


class Grid(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    bpm: float = Field(ge=20,le=400)
    first_beat: float = Field(ge=0)
    notation_start: float | None = Field(default=None,ge=0)


@router.post('/jobs/{job_id}/notation')
def rescore(job_id: str, grid: Grid):
    state = state_or_404(job_id)
    if state['status']!='done':
        raise HTTPException(409,'Job is not complete')
    if grid.first_beat > state['duration']:
        raise HTTPException(422,'First beat must be inside the audio duration')
    if grid.notation_start is not None and grid.notation_start >= (state.get('notation_window') or {}).get('end',state['duration']):
        raise HTTPException(422,'Notation start must be before the end of the playing passage')
    try:
        return service.notation(job_id,grid.bpm,grid.first_beat,grid.notation_start)
    except ValueError as exc:
        raise HTTPException(422,str(exc))


@router.post('/jobs/{job_id}/delete')
def delete_job(job_id:str):
    """Delete an app-made (transcription) score and its practice records."""
    import json,shutil
    state=state_or_404(job_id)
    if state.get('score_id'):raise HTTPException(409,'PDF 악보는 악보 탭에서 지워 주세요')
    with service.LOCK:
        if state['status'] in ('uploading','queued','running'):raise HTTPException(409,'채보가 끝난 뒤 삭제해 주세요')
        root=service.folder(job_id)
        for path in root.glob('practice/*/state.json'):
            if json.loads(path.read_text(encoding='utf-8'))['status'] in ('uploading','running','queued'):
                raise HTTPException(409,'연주 점검이 끝난 뒤 삭제해 주세요')
        shutil.rmtree(root)
    return dict(deleted=True)
