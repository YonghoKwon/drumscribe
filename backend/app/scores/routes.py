import re
from pathlib import Path
from typing import Annotated, Literal
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from backend.app.scores import service
from backend.app.jobs import service as jobs
from backend.app.notation.instruments import INSTRUMENTS
from backend.app.state import SCORE_STATUSES, records

router=APIRouter(prefix='/api')


def display_filename(value):
    """Recover multipart legacy bytes only when they form a Korean filename.

    Correct Unicode from browser FormData is always preserved. Starlette's
    latin-1 fallback can otherwise expose raw UTF-8 or Windows CP949 bytes.
    """
    value=(value or 'PDF 악보').replace('\\','/').rsplit('/',1)[-1]
    if any('\uac00'<=c<='\ud7a3' for c in value):return value
    try:raw=value.encode('latin-1')
    except UnicodeEncodeError:return value
    for encoding in ('utf-8','cp949'):
        try:decoded=raw.decode(encoding)
        except UnicodeDecodeError:continue
        if sum('\uac00'<=c<='\ud7a3' for c in decoded)>=2:return decoded
    return value


def state_or_404(score_id):
    try:return service.read(score_id)
    except (FileNotFoundError,ValueError):raise HTTPException(404,'악보를 찾을 수 없어요')


@router.post('/scores',status_code=202)
async def upload(file:UploadFile=File(...)):
    score_id=None;target=None
    try:
        if Path(file.filename or '').suffix.lower()!='.pdf':raise HTTPException(415,'PDF 파일을 골라 주세요')
        try:score_id,target=service.create(display_filename(file.filename))
        except jobs.QueueFull as exc:raise HTTPException(429,str(exc))
        size=0
        with target.open('wb') as f:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>20*1024*1024:raise HTTPException(413,'PDF는 20MB까지 올릴 수 있어요')
                f.write(chunk)
        with target.open('rb') as f:header=f.read(5)
        if not size or header!=b'%PDF-':raise HTTPException(422,'PDF 파일을 읽을 수 없어요')
        service.update(score_id,status='queued',progress=5)
        jobs.EXECUTOR.submit(service.process,score_id)
        return dict(id=score_id,status_url=f'/api/scores/{score_id}')
    except BaseException:
        if score_id:
            if target:target.unlink(missing_ok=True)
            service.update(score_id,status='failed',error='PDF를 올리지 못했어요');jobs.release(score_id)
        raise
    finally:await file.close()


@router.get('/scores')
def listing():
    with jobs.LOCK:
        rows = [state for _, state in records(service.SCORES.glob('*/state.json'), service.FIELDS,
                                              statuses=SCORE_STATUSES)]
    return sorted(rows,key=lambda x:x['updated_at'],reverse=True)


@router.get('/practice-scores')
def references():
    return service.practice_references()


@router.get('/library')
def library():
    return service.library()


@router.get('/scores/{score_id}')
def status(score_id:str):return state_or_404(score_id)


@router.get('/scores/{score_id}/score')
def get_score(score_id:str):
    state=state_or_404(score_id)
    if state['status']!='ready':raise HTTPException(409,'아직 악보를 읽고 있어요')
    return dict(state=state,score=service.score(score_id))


@router.get('/scores/{score_id}/assets/{name}')
def asset(score_id:str,name:str):
    state=state_or_404(score_id)
    if name in ('score.musicxml','events.json'):
        path=service.folder(score_id)/f'revision-{state["revision"]}'/name
    elif re.fullmatch(r'page-[1-9][0-9]?(?:-large)?\.png',name) or name=='source.pdf':path=service.folder(score_id)/name
    else:raise HTTPException(404,'파일을 찾을 수 없어요')
    if not path.is_file():raise HTTPException(404,'파일을 찾을 수 없어요')
    return FileResponse(path,headers={'Cache-Control':'no-store'})


class Hit(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    instrument:str
    tick:float=Field(ge=0,lt=128)
    flam:bool=False
    ghost:bool=False
    accent:bool=False
    duration_quarters:str|None=None
    tremolo_slashes:int|None=Field(default=None,ge=1,le=3)
    @field_validator('instrument')
    @classmethod
    def instrument_known(cls,v):
        if v not in INSTRUMENTS:raise ValueError('Unknown instrument')
        return v


class Edit(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    revision:int=Field(ge=1)
    measure:int|None=Field(default=None,ge=0,le=10000)
    operation:str='edit'
    bpm:float|None=Field(default=None,ge=20,le=400)
    time_signature:str|None=None
    hits:list[Hit]|None=Field(default=None,max_length=1024)
    reviewed:bool=False
    signature_scope:Literal['bar','until_change','all']|None=None
    drop_overflow:bool=False
    pass_measures:list[Annotated[int,Field(ge=1,le=10000)]]|None=Field(default=None,min_length=1,max_length=10000)
    @field_validator('operation')
    @classmethod
    def valid_operation(cls,v):
        if v not in ('edit','add','delete'):raise ValueError('Unknown operation')
        return v
    @field_validator('time_signature')
    @classmethod
    def valid_signature(cls,v):
        if v is not None and not re.fullmatch(r'(?:[1-9]|1[0-6])/(?:2|4|8|16)',v):raise ValueError('Invalid time signature')
        return v
    @model_validator(mode='after')
    def pass_alone(self):
        if self.pass_measures is not None and self.model_fields_set-{'revision','pass_measures','drop_overflow'}:raise ValueError('Pass bars without other changes')
        return self


@router.post('/scores/{score_id}/edit')
def edit(score_id:str,patch:Edit):
    state=state_or_404(score_id)
    if state['status']!='ready':raise HTTPException(409,'악보를 읽은 뒤 수정해 주세요')
    if patch.operation!='edit' and patch.measure is None:raise HTTPException(422,'마디 번호를 골라 주세요')
    try:return service.edit(score_id,patch)
    except service.EditRefused as exc:raise HTTPException(409,exc.detail)
    except ValueError as exc:raise HTTPException(409,str(exc))


class Revision(BaseModel):
    revision:int=Field(ge=1)


class MappingAnswer(Revision):
    question_id:str=Field(max_length=64)
    instrument:str


class KitAnswer(Revision):
    answers:dict[str,str]


@router.post('/scores/{score_id}/kit')
def kit(score_id:str,body:KitAnswer):
    state_or_404(score_id)
    try:return service.kit(score_id,body.revision,body.answers)
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.post('/scores/{score_id}/mapping')
def mapping(score_id:str,body:MappingAnswer):
    state=state_or_404(score_id)
    if state['status']!='ready':raise HTTPException(409,'악보를 읽은 뒤 답해 주세요')
    try:return service.mapping(score_id,body.revision,body.question_id,body.instrument)
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.post('/scores/{score_id}/restore')
def restore(score_id:str,body:Revision):
    state=state_or_404(score_id)
    if body.revision>state['revision']:raise HTTPException(422,'수정 이력을 찾을 수 없어요')
    try:return service.snapshot(score_id,service.score(score_id,body.revision),'되돌리기',state['revision'])
    except FileNotFoundError:raise HTTPException(404,'수정 이력을 찾을 수 없어요')


@router.post('/scores/{score_id}/confirm')
def confirm(score_id:str,body:Revision):
    state_or_404(score_id)
    try:return service.confirm(score_id,body.revision)
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.post('/scores/{score_id}/delete')
def delete(score_id:str):
    state_or_404(score_id)
    try:service.delete(score_id)
    except ValueError as exc:raise HTTPException(409,str(exc))
    return dict(deleted=True)


class Title(BaseModel):
    title:str=Field(max_length=2000)


@router.post('/scores/{score_id}/rename')
def rename(score_id:str,body:Title):
    state_or_404(score_id)
    try:return service.rename(score_id,body.title)
    except ValueError as exc:raise HTTPException(422,str(exc))


@router.post('/scores/{score_id}/retry',status_code=202)
def retry(score_id:str):
    state_or_404(score_id)
    try:return service.retry(score_id)
    except jobs.QueueFull as exc:raise HTTPException(429,str(exc))
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.get('/scores/{score_id}/versions')
def versions(score_id:str):
    state_or_404(score_id)
    return service.versions(score_id)


@router.post('/scores/{score_id}/versions/{job_id}/delete')
def delete_version(score_id:str,job_id:str):
    state_or_404(score_id)
    try:return service.delete_version(score_id,job_id)
    except FileNotFoundError:raise HTTPException(404,'이 버전을 찾을 수 없어요')
    except ValueError as exc:raise HTTPException(409,str(exc))
