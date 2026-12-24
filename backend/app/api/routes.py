from pathlib import Path
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
import hashlib
import json
import re
from tempfile import TemporaryDirectory
import asyncio
from urllib.parse import quote
from fastapi.responses import FileResponse, Response
from backend.app.notation.midi import score_midi
from pydantic import BaseModel, Field, ConfigDict
from backend.app.jobs import service
from backend.app.practice import service as practice
from backend.app.practice.log import PracticeMetadata
from backend.app.scores.service import ensure_deletable

router = APIRouter(prefix='/api')
MAX_BYTES = 128*1024*1024
EXTENSIONS = {'.wav','.mp3','.m4a','.mp4','.flac','.ogg','.aac','.webm'}
ALIGN_STAGES = {}


def alignment_cache(job_id, digest):
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise HTTPException(422, '파일 식별값을 확인해 주세요')
    if state_or_404(job_id)['status'] != 'done':
        raise HTTPException(409, '악보 준비가 끝나지 않았어요')
    folder = service.folder(job_id)
    raw = (folder/'events.json').read_bytes()
    xml = (folder/'score.musicxml').read_bytes()
    signature = hashlib.sha256(raw)
    signature.update(xml)
    key = signature.hexdigest()
    root = service.runtime.VAR/'cache'/'file-align-v5'/key
    return root/(digest+'.json'), raw, xml


@router.get('/jobs/{job_id}/file-alignment/{digest}')
def cached_alignment(job_id: str, digest: str, progress: bool=False):
    path, _, _ = alignment_cache(job_id, digest)
    if progress:
        with service.LOCK:
            return ALIGN_STAGES.get(path)
    return json.loads(path.read_bytes()) if path.exists() else None


@router.post('/jobs/{job_id}/file-alignment/{digest}')
async def file_alignment(job_id: str, digest: str, request: Request, refresh: bool=False):
    path, raw, xml = alignment_cache(job_id, digest)
    if path.exists() and not refresh:
        return json.loads(path.read_bytes())
    with service.LOCK:
        if path in service.PENDING or len(service.PENDING) >= service.MAX_PENDING:
            raise HTTPException(429, '다른 분석을 기다리는 중', headers={'Retry-After': '10'})
        service.PENDING.add(path)
        ALIGN_STAGES[path] = 'uploading'

    def stage(name):
        with service.LOCK:
            ALIGN_STAGES[path] = name
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as tmp:
            source = Path(tmp)/'recording'
            checksum = hashlib.sha256()
            with source.open('wb') as stream:
                async for block in request.stream():
                    if stream.tell()+len(block)>MAX_BYTES:
                        raise HTTPException(413, '128 MiB 이하의 파일을 골라 주세요')
                    stream.write(block)
                    checksum.update(block)
            if checksum.hexdigest()!=digest:
                raise HTTPException(422, '파일을 다시 골라 주세요')

            def analyze():
                import soundfile as sf
                from backend.app.pipeline.audio import decode
                from backend.app.practice.file_alignment import align, with_bar_lengths, precise_alignment, needs_precise, verify_recording
                stage('light')
                decoded = decode(source, Path(tmp)/'audio.wav', channels=1, rate=22050)
                samples, rate = sf.read(decoded, dtype='float32')
                score = with_bar_lengths(json.loads(raw), xml)
                result = align(score, samples, rate)
                if needs_precise(score, result):
                    from backend.app.pipeline.transcribe import transcribe
                    stage('decoding')
                    decode(source, decoded)
                    stage('transcribing')
                    performance = transcribe(decoded)
                    stage('comparing')
                    result = verify_recording(score, samples, rate, result, precise_alignment(score, performance))
                candidate = Path(tmp)/'result.json'
                candidate.write_text(json.dumps(result), encoding='utf8')
                candidate.replace(path)
                return result

            try:
                stage('queued')
                work = asyncio.get_running_loop().run_in_executor(service.EXECUTOR, analyze)
                try:
                    return await asyncio.shield(work)
                except asyncio.CancelledError:
                    # Keep the upload alive until the worker releases it.
                    await work
                    raise
            except ValueError as exc:
                raise HTTPException(422, '파일 소리를 분석할 수 없어요') from exc
    finally:
        with service.LOCK:
            ALIGN_STAGES.pop(path, None)
            service.release(path)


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
        service.update(job_id,status='failed',error='Upload was not accepted',source=None)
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
        title = (re.sub(r'[\\/:*?"<>|]', '_', re.sub(r'\.(?:pdf|wav|mp3|m4a|mp4|flac|ogg|aac|webm)$', '', state['title'], flags=re.I)) if state.get('title')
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
async def practice_upload(job_id: str, request: Request, file: UploadFile=File(...),
                          start_bar: int | None = Form(None, ge=1),
                          end_bar: int | None = Form(None, ge=1),
                          start_seconds: float | None = Form(None, ge=0, allow_inf_nan=False),
                          start_bpm: float | None = Form(None, ge=20, le=400, allow_inf_nan=False),
                          revision: int | None = Form(None, ge=0),
                          request_id: str | None = Form(None),
                          log: str | None = Form(None)):
    try:
        state = state_or_404(job_id)
        if state['status']!='done':
            raise HTTPException(409,'Job is not complete')
        extension = Path(file.filename or '').suffix.lower()
        if extension not in EXTENSIONS:
            raise HTTPException(415,'Unsupported audio extension')
        form = await request.form()
        if 'request_id' in form and (request_id is None or not re.fullmatch('[0-9a-fA-F]{32}', request_id)):
            raise HTTPException(422, '점검 번호를 확인해 주세요')
        metadata = None
        if 'log' in form:
            try:
                if log is None or len(log.encode('utf-8')) > 1024:
                    raise ValueError('Practice log size')
                metadata = PracticeMetadata.model_validate_json(log).model_dump()
            except ValueError as exc:
                raise HTTPException(422, '연습 기록 입력값을 확인해 주세요') from exc
        options = dict(start_bar=start_bar, end_bar=end_bar, start_seconds=start_seconds,
                       start_bpm=start_bpm, revision=revision)
        if any(key in form and value is None for key, value in options.items()):
            raise HTTPException(422, '빈 연습 조건을 확인해 주세요')
        try:
            practice_id, destination = practice.create(job_id, extension,
                                                       request_id=request_id.lower() if request_id else None,
                                                       metadata=metadata, **options)
        except service.QueueFull as exc:
            raise HTTPException(429, str(exc), headers={'Retry-After': '10'})
        except practice.RevisionChanged as exc:
            raise HTTPException(409, str(exc))
        except practice.UploadNotAccepted as exc:
            raise HTTPException(409, str(exc)) from exc
        except FileNotFoundError:
            raise HTTPException(404, 'Score not found')
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    except BaseException:
        await file.close()
        raise
    try:
        accepted = {'id': practice_id, 'status_url': f'/api/jobs/{job_id}/practice/{practice_id}'}
        if destination is None:
            return accepted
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
        return accepted
    except BaseException:
        destination.unlink(missing_ok=True)
        practice.update(job_id,practice_id,status='failed',error='Upload was not accepted')
        service.release(destination.parent)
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
    import shutil
    state=state_or_404(job_id)
    if state.get('score_id'):raise HTTPException(409,'PDF 악보는 악보 탭에서 지워 주세요')
    with service.LOCK:
        if state['status'] in ('uploading','queued','running'):raise HTTPException(409,'채보가 끝난 뒤 삭제해 주세요')
        root=service.folder(job_id)
        try:
            ensure_deletable(root)
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        original=service.owned_source(state)
        shutil.rmtree(root)
        if original:original.unlink(missing_ok=True)
    return dict(deleted=True)


class Title(BaseModel):
    title: str = Field(max_length=2000)


@router.post('/jobs/{job_id}/rename')
def rename_job(job_id: str, body: Title):
    state = state_or_404(job_id)
    if state.get('score_id'):
        raise HTTPException(409, 'PDF 악보의 이름은 악보 탭에서 바꿔 주세요')
    try:
        return service.update(job_id, title=service.clean_title(body.title))
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@router.post('/jobs/{job_id}/retry', status_code=202)
def retry_job(job_id: str):
    state_or_404(job_id)
    try:
        return service.retry(job_id)
    except service.QueueFull as exc:
        raise HTTPException(429, str(exc), headers={'Retry-After': '10'})
    except ValueError as exc:
        raise HTTPException(409, str(exc))
