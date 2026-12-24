"""Revision snapshots and explicit confirmation; local copyrighted assets only."""
from copy import deepcopy
import json
from pathlib import Path
import re
import shutil
import uuid
from backend.app import runtime
from backend.app.jobs import service as jobs
from backend.app.practice import service as practice
from backend.app.state import ACTIVE, SCORE_STATUSES, read_record, records
from backend.app.scores.importer import read_pdf, events, answer_mapping, bar_ticks
from backend.app.scores.notation import write_score
from backend.app.scores.tempo import practice_bpm

SCORES=runtime.VAR/'scores'
FIELDS={'id':str,'status':str,'updated_at':str,'revision':int}


def recover():
    for path,state in records(SCORES.glob('*/state.json'),FIELDS,statuses=SCORE_STATUSES):
        if state['status'] in ACTIVE:
            state.update(status='failed',error='서버가 다시 시작됐어요. PDF를 다시 올려 주세요')
            jobs.write_json(path,state)


def folder(score_id):
    if not re.fullmatch('[0-9a-f]{32}',score_id):raise FileNotFoundError('Score not found')
    return SCORES/score_id


def read(score_id):
    with jobs.LOCK:return read_record(folder(score_id)/'state.json',FIELDS,statuses=SCORE_STATUSES)


def score(score_id,revision=None):
    with jobs.LOCK:
        state=read(score_id);revision=state['revision'] if revision is None else revision
        return json.loads((folder(score_id)/f'revision-{revision}/score.json').read_text(encoding='utf-8'))


def update(score_id,**values):
    state=read(score_id);state.update(values,updated_at=jobs.now());jobs.write_json(folder(score_id)/'state.json',state);return state


def create(title):
    with jobs.LOCK:
        if len(jobs.PENDING)>=jobs.MAX_PENDING:raise jobs.QueueFull('앞선 작업이 끝난 뒤 다시 올려 주세요')
        score_id=uuid.uuid4().hex;target=folder(score_id);target.mkdir(parents=True)
        jobs.write_json(target/'state.json',dict(id=score_id,title=title[:160],status='uploading',progress=0,revision=0,confirmed=False,created_at=jobs.now(),updated_at=jobs.now()))
        jobs.PENDING.add(score_id);return score_id,target/'source.pdf'


def snapshot(score_id,data,action,expected_revision=None):
    with jobs.LOCK:
        state=read(score_id)
        if expected_revision is not None and state['revision']!=expected_revision:raise ValueError('다른 창에서 수정됐어요. 다시 불러와 주세요')
        revision=state['revision']+1;target=folder(score_id)/f'revision-{revision}';target.mkdir()
        data=deepcopy(data)
        for n,b in enumerate(data['bars']):b['number']=n+1
        write_score(data,target/'score.musicxml');jobs.write_json(target/'score.json',data)
        notation=dict(bpm=data['bpm'],time_signature=data['time_signature'],measure_count=len(data['bars']),grid=16)
        if any('bpm' in b or 'pickup_quarters' in b for b in data['bars']):
            notation['bars']=[dict(ticks=bar_ticks(b),bpm=practice_bpm(b,data['bpm'])) for b in data['bars']]
        jobs.write_json(target/'events.json',dict(events=events(data),notation=notation))
        history=state.get('history',[])+[dict(revision=revision,action=action,at=jobs.now())]
        return update(score_id,status='ready',progress=100,revision=revision,confirmed=False,bpm=data['bpm'],measure_count=len(data['bars']),
                      review_measures=[b['number'] for b in data['bars'] if b['review']],history=history)


def process(score_id):
    try:
        update(score_id,status='running',progress=10)
        data=read_pdf(folder(score_id)/'source.pdf',folder(score_id),retain_notation=True)
        snapshot(score_id,data,'PDF 가져오기')
    except Exception as exc:
        update(score_id,status='failed',error=str(exc)[:400],progress=100)
    finally:jobs.release(score_id)


def edit(score_id,patch):
    with jobs.LOCK:
        data=score(score_id)
        if patch.bpm is not None:data['bpm']=patch.bpm
        if patch.time_signature is not None:
            for b in data['bars']:
                if b['time_signature']!=patch.time_signature:b.pop('engraved',None)
                b['time_signature']=patch.time_signature
        if patch.operation=='add':
            if len(data['bars'])>=10000:raise ValueError('마디는 10000개까지 저장할 수 있어요')
            index=patch.measure
            if not 0<=index<=len(data['bars']):raise ValueError('마디 번호를 확인해 주세요')
            signature=patch.time_signature or data['time_signature']
            data['bars'].insert(index,dict(number=index+1,source_measure=None,page=None,source_rect=None,staff_rect=None,hits=[],review=[],rhythm=[],time_signature=signature,duration_valid=True))
        elif patch.operation=='delete':
            if len(data['bars'])<=1 or not 1<=patch.measure<=len(data['bars']):raise ValueError('최소 한 마디는 남겨 주세요')
            data['bars'].pop(patch.measure-1)
        elif patch.hits is not None:
            if not 1<=patch.measure<=len(data['bars']):raise ValueError('마디 번호를 확인해 주세요')
            bar=data['bars'][patch.measure-1]
            n,d=map(int,bar['time_signature'].split('/'))
            if any(h.tick>=n*16/d for h in patch.hits):raise ValueError('타격이 마디 길이를 벗어났어요')
            hits=[h.model_dump(exclude_defaults=True) for h in patch.hits]
            if bar.get('engraved'):
                # The grid submits only editable fields, even for a BPM-only save.
                from collections import defaultdict,deque
                original=defaultdict(deque)
                for h in bar['hits']:original[h['instrument'],h['tick']].append(h)
                for i,h in enumerate(hits):
                    matches=original[h['instrument'],h['tick']]
                    if matches:
                        saved=matches.popleft()
                        fields=type(patch.hits[i]).model_fields
                        hits[i]={**{k:v for k,v in saved.items() if k not in fields},**h}
                if hits!=bar['hits']:
                    bar.pop('engraved')
                    bar.pop('tie_continuations',None)
            bar['hits']=hits
        if patch.reviewed and patch.measure and 1<=patch.measure<=len(data['bars']):data['bars'][patch.measure-1]['review']=[]
        data['time_signature']=data['bars'][0]['time_signature']
        for b in data['bars']:
            n,d=map(int,b['time_signature'].split('/'))
            if any(h['tick']>=n*16/d for h in b['hits']):raise ValueError('박자표를 바꾸기 전에 범위 밖 타격을 지워 주세요')
        return snapshot(score_id,data,'마디 수정',patch.revision)


def mapping(score_id,revision,question_id,instrument):
    with jobs.LOCK:
        data=score(score_id)
        answer_mapping(data,question_id,instrument)
        label='하이햇' if instrument=='closed_hat' else '라이드'
        return snapshot(score_id,data,f'악보 전체 X 음표: {label}',revision)


def kit(score_id,revision,answers):
    with jobs.LOCK:
        data=score(score_id)
        expected={q['id'] for q in data.get('questions',[]) if not q['answer']}
        if not expected or set(answers)!=expected:
            raise ValueError('악보 전체 질문에 답해 주세요')
        for question_id,instrument in answers.items():
            answer_mapping(data,question_id,instrument)
        return snapshot(score_id,data,'악보 전체 해석 확정',revision)


def confirm(score_id,revision):
    with jobs.LOCK:
        state=read(score_id)
        if state['status']!='ready' or revision!=state['revision']:raise ValueError('최신 악보를 확인한 뒤 확정해 주세요')
        if state.get('confirmed'):return state
        # A separate immutable snapshot lets the existing /practice pipeline
        # consume a PDF reference without pretending it was transcribed audio.
        job_id,_=jobs._create('drums','.wav');target=jobs.folder(job_id)
        source=folder(score_id)/f'revision-{revision}'
        for name in ('score.musicxml','events.json'):shutil.copyfile(source/name,target/name)
        data=score(score_id);payload=json.loads((target/'events.json').read_text(encoding='utf-8'))
        duration=sum(bar_ticks(b)*15/practice_bpm(b,data['bpm']) for b in data['bars'])
        jobs.write_json(target/'raw.json',dict(events=payload['events'],duration=duration))
        jobs.update(job_id,status='done',stage='done',progress=100,source_type='pdf',score_id=score_id,score_revision=revision,
                    title=state['title'],bpm=data['bpm'],first_beat=0,duration=duration,measure_count=len(data['bars']),
                    result=dict(musicxml=f'/api/jobs/{job_id}/score.musicxml',events=f'/api/jobs/{job_id}/events.json'))
        return update(score_id,confirmed=True,practice_job_id=job_id,backing_jobs=state.get('backing_jobs',[])+[job_id])


def delete(score_id):
    with jobs.LOCK:
        state=read(score_id)
        if state['status'] in ACTIVE:raise ValueError('가져오기가 끝난 뒤 삭제해 주세요')
        for job_id in state.get('backing_jobs',[]):
            try:jobs.read(job_id)
            except FileNotFoundError as exc:raise ValueError('읽을 수 없는 기준 악보가 있어 삭제할 수 없어요') from exc
            practice.ensure_deletable(jobs.folder(job_id))
        for job_id in state.get('backing_jobs',[]):shutil.rmtree(jobs.folder(job_id))
        shutil.rmtree(folder(score_id))
