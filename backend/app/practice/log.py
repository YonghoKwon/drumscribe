"""Local practice summaries only; no recordings or score copies in the log."""
from datetime import datetime, timezone
import json,re,uuid,threading
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,field_validator
from backend.app import runtime
from backend.app.state import invalid_record, read_record

router=APIRouter(prefix='/api/practice-log')
LOGS=runtime.VAR/'practice-log'
LOCK=threading.Lock()

class Entry(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    screen:str=Field(pattern='^(beat|live)$')
    title:str=Field(max_length=240)
    start_bar:int=Field(default=1,ge=1,le=10000)
    end_bar:int=Field(default=1,ge=1,le=10000)
    target_bpm:float=Field(ge=20,le=400)
    ok_ratio:float=Field(ge=0,le=1)
    mean_ms:float=Field(ge=-10000,le=10000)
    hits:int=Field(ge=0,le=10000000)
    tempo_start:float=Field(ge=1,le=1000)
    tempo_end:float=Field(ge=1,le=1000)
    silent_ratio:float|None=Field(default=None,ge=0,le=1)

class Analysis(BaseModel):
    """Summary of one recorded tempo check; `report` reopens the result without sound."""
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    screen:str=Field(pattern='^beat$')
    kind:str=Field(pattern='^analysis$')
    title:str=Field(max_length=240)
    target_bpm:float|None=Field(default=None,ge=20,le=400)
    bpm_average:float=Field(ge=1,le=1000)
    keep_ratio:float=Field(ge=0,le=1)
    even_ms:float=Field(ge=0,le=10000)
    even_label:str=Field(max_length=40)
    trend_label:str=Field(max_length=40)
    spots:list[str]=Field(max_length=5)
    report:dict

    @field_validator('report')
    @classmethod
    def bounded(cls,value):
        try:size=len(json.dumps(value,allow_nan=False))
        except ValueError:raise ValueError('report must hold finite numbers')
        if size>200_000:raise ValueError('report is too large')
        return value

def read(path):
    row = read_record(path, {'id': str, 'date': str})
    model = Analysis if row.get('kind') == 'analysis' else Entry
    try:
        model.model_validate({key: value for key, value in row.items() if key not in ('id', 'date')})
    except ValueError as exc:
        raise invalid_record(path) from exc
    return row


@router.get('')
def listing():
    with LOCK:
        LOGS.mkdir(parents=True,exist_ok=True)
        rows=[]
        for p in LOGS.glob('*.json'):
            try:rows.append(read(p))
            except FileNotFoundError:continue
    return sorted(rows,key=lambda r:r['date'],reverse=True)[:500]

@router.post('',status_code=201)
def create(entry:Entry|Analysis):
    if isinstance(entry,Entry) and entry.end_bar<entry.start_bar:raise HTTPException(422,'끝 마디를 확인해 주세요')
    row={**entry.model_dump(),'id':uuid.uuid4().hex,'date':datetime.now(timezone.utc).isoformat()}
    with LOCK:
        LOGS.mkdir(parents=True,exist_ok=True);dest=LOGS/(row['id']+'.json');temp=dest.with_suffix('.tmp')
        temp.write_text(json.dumps(row,ensure_ascii=False)+'\n',encoding='utf-8');temp.replace(dest)
    return row

@router.delete('/{entry_id}',status_code=204)
def delete(entry_id:str):
    if not re.fullmatch('[0-9a-f]{32}',entry_id):raise HTTPException(404,'연습 기록을 찾을 수 없어요')
    with LOCK:
        path=LOGS/(entry_id+'.json')
        try:read(path)
        except FileNotFoundError:raise HTTPException(404,'연습 기록을 찾을 수 없어요')
        path.unlink()
