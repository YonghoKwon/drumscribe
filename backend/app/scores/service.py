"""Revision snapshots and explicit confirmation; local copyrighted assets only."""
from copy import deepcopy
from collections import Counter, defaultdict, deque
from fractions import Fraction as F
import json
import logging
import re
import shutil
import uuid
from backend.app import runtime
from backend.app.jobs import service as jobs
from backend.app.notation.instruments import INSTRUMENTS
from backend.app.practice import log as practice_log
from backend.app.practice import service as practice
from backend.app.state import ACTIVE, JOB_STATUSES, SCORE_STATUSES, read_record, records
from backend.app.scores.importer import read_pdf, events, answer_mapping, bar_ticks
from backend.app.scores.notation import write_score
from backend.app.scores.tempo import practice_bpm

SCORES=runtime.VAR/'scores'
FIELDS={'id':str,'status':str,'updated_at':str,'revision':int}
METER_REASON='음길이 합이 박자표와 달라요'
SCAN_REASON='스캔한 악보는 틀릴 수 있으니 확인해 주세요'
# Reasons about time are never passed in bulk. score-edit.mjs shows the choice by the same words.
ALONE=re.compile('박자|박과|시작 박|빠르기|BPM|길이|음가|시점')


class EditRefused(ValueError):
    """Nothing was saved. `detail` lets the screen offer the right choice."""
    def __init__(self,code,message,**details):
        super().__init__(message)
        self.detail=dict(code=code,message=message,**details)


def recover():
    for path,state in records(SCORES.glob('*/state.json'),FIELDS,statuses=SCORE_STATUSES):
        if state['status'] in ACTIVE:
            # An upload cut in half is not a PDF that can be read again.
            if state['status']=='uploading':(path.parent/'source.pdf').unlink(missing_ok=True)
            state.update(status='failed',error='서버가 다시 시작돼서 다 읽지 못했어요')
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
    with jobs.LOCK:
        state=read(score_id);state.update(values,updated_at=jobs.now());jobs.write_json(folder(score_id)/'state.json',state);return state


def create(title):
    with jobs.LOCK:
        if len(jobs.PENDING)>=jobs.MAX_PENDING:raise jobs.QueueFull('앞선 작업이 끝난 뒤 다시 올려 주세요')
        score_id=uuid.uuid4().hex;target=folder(score_id);target.mkdir(parents=True)
        jobs.write_json(target/'state.json',dict(id=score_id,title=title[:160],status='uploading',progress=0,revision=0,confirmed=False,created_at=jobs.now(),updated_at=jobs.now()))
        jobs.PENDING.add(score_id);return score_id,target/'source.pdf'


def _notation(data):
    notation=dict(bpm=data['bpm'],time_signature=data['time_signature'],measure_count=len(data['bars']),grid=16)
    if any('bpm' in b or 'pickup_quarters' in b or b['time_signature']!=data['time_signature'] for b in data['bars']):
        notation['bars']=[dict(ticks=bar_ticks(b),bpm=practice_bpm(b,data['bpm'])) for b in data['bars']]
    return notation


def snapshot(score_id,data,action,expected_revision=None):
    with jobs.LOCK:
        state=read(score_id)
        if expected_revision is not None and state['revision']!=expected_revision:raise ValueError('다른 창에서 수정됐어요. 다시 불러와 주세요')
        revision=state['revision']+1;target=folder(score_id)/f'revision-{revision}';target.mkdir()
        data=deepcopy(data)
        for n,b in enumerate(data['bars']):b['number']=n+1
        write_score(data,target/'score.musicxml');jobs.write_json(target/'score.json',data)
        jobs.write_json(target/'events.json',dict(events=events(data),notation=_notation(data)))
        history=state.get('history',[])+[dict(revision=revision,action=action,at=jobs.now())]
        return update(score_id,status='ready',progress=100,revision=revision,confirmed=False,bpm=data['bpm'],measure_count=len(data['bars']),
                      review_measures=[b['number'] for b in data['bars'] if b['review']],history=history)


def process(score_id):
    try:
        update(score_id,status='running',progress=10)
        data=read_pdf(folder(score_id)/'source.pdf',folder(score_id),retain_notation=True)
        _sharp_pages(folder(score_id))
        snapshot(score_id,data,'PDF 가져오기')
    except Exception as exc:
        update(score_id,status='failed',error=str(exc)[:400],progress=100)
    finally:jobs.release(score_id)


def _sharp_pages(target):
    """One printed bar fills a phone, so keep the pages at twice the reader's preview size."""
    import pypdfium2
    try:
        with pypdfium2.PdfDocument(target/'source.pdf') as pdf:
            for index in range(len(pdf)):
                page=pdf[index];bitmap=page.render(scale=3)
                bitmap.to_pil().save(target/f'page-{index+1}-large.png')
                bitmap.close();page.close()
    except Exception:
        logging.getLogger(__name__).exception('Could not draw the larger PDF pages')


def retry(score_id):
    with jobs.LOCK:
        state=read(score_id);target=folder(score_id)
        if state['status']!='failed' or not (target/'source.pdf').is_file():
            raise ValueError('PDF가 남아 있지 않아요. 파일을 다시 골라 주세요')
        if len(jobs.PENDING)>=jobs.MAX_PENDING:raise jobs.QueueFull('앞선 작업이 끝난 뒤 다시 시도해 주세요')
        # A stop between writing the folder and the state leaves a revision nobody refers to.
        if state['revision']==0:shutil.rmtree(target/'revision-1',ignore_errors=True)
        jobs.PENDING.add(score_id)
        state=update(score_id,status='queued',progress=5,error=None)
        jobs.EXECUTOR.submit(process,score_id)
        return state


def _change_bar_count(data,patch,signature=None):
    bars,index=data['bars'],patch.measure
    if patch.operation=='add':
        if len(bars)>=10000:raise ValueError('마디는 10000개까지 저장할 수 있어요')
        if not 0<=index<=len(bars):raise ValueError('마디 번호를 확인해 주세요')
        signature=signature or bars[max(0,index-1)]['time_signature']
        bars.insert(index,dict(number=index+1,source_measure=None,page=None,source_rect=None,staff_rect=None,hits=[],review=[],rhythm=[],time_signature=signature,duration_valid=True))
    else:
        if len(bars)<=1 or not 1<=index<=len(bars):raise ValueError('최소 한 마디는 남겨 주세요')
        bars.pop(index-1)


def _signature_range(bars,index,scope):
    if scope=='all':return range(len(bars))
    end=index+1
    if scope=='until_change':
        while end<len(bars) and bars[end]['time_signature']==bars[index]['time_signature']:end+=1
    return range(index,end)


def _set_signature(bar,signature):
    """Change one bar's meter. Notes already printed for that length stay as printed."""
    n,d=map(int,signature.split('/'));length=F(n*4,d)
    pickup=F(bar['pickup_quarters']) if 'pickup_quarters' in bar else None
    if pickup and pickup>length:
        raise EditRefused('pickup',f"{bar['number']}마디는 {float(pickup):g}박짜리 못갖춘마디라 {signature}로 줄일 수 없어요")
    bar['time_signature']=signature
    expected=pickup or length
    read_lengths={F(x) for x in (bar.get('voice_durations') or {}).values()} or (
        {F(bar['duration_quarters'])} if bar.get('duration_quarters') else set())
    flagged=any(r.get('reason')==METER_REASON for r in bar['review'])
    if read_lengths=={expected}:
        bar['duration_valid']=True
        if flagged:bar['review']=[r for r in bar['review'] if r.get('reason')!=METER_REASON]
        return
    # The printed rhythm no longer fills the bar exactly, so it is drawn from its hits.
    _draw_from_hits(bar)
    if flagged:
        bar['duration_valid']=False
        bar['review']=[{**r,'expected':str(expected)} if r.get('reason')==METER_REASON else r for r in bar['review']]
    else:
        bar['duration_valid']=True
        if read_lengths:
            bar['duration_quarters']=str(expected)
            bar.pop('voice_durations',None)


def _draw_from_hits(bar):
    bar.pop('engraved',None)
    if 'pickup_quarters' in bar:bar['written_quarters']=bar['pickup_quarters']


def _printed_head(data,bar,hit):
    """Give an added hit the place of a chord already printed at that moment, if there is one."""
    heads=[*bar['hits'],*bar.get('tie_continuations',[])]
    at=F(str(hit['tick']))/4
    beside=next((h for h in heads if 'nominal_start' in h and 'group_x' in h and F(h['nominal_start'])==at
                 and any(r.get('voice',1)==h['voice'] and r['x']==h['group_x'] and r['position']==h['nominal_start']
                         and not r.get('implicit') for r in bar['rhythm'])),None)
    if beside is None:return None
    same=next((h for b in data['bars'] for h in b['hits'] if h['instrument']==hit['instrument'] and 'source_step' in h),None)
    spec=INSTRUMENTS[hit['instrument']]
    head=dict(source_step=same['source_step'],source_head=same['source_head']) if same else dict(
        source_step=38-spec.octave*7-'CDEFGAB'.index(spec.step),
        source_head={'x':'0xe0a9','circle-x':'0xe0b3','diamond':'0xe0db'}.get(spec.head,'0xe0a4'))
    return {**{k:beside[k] for k in ('voice','group_x','nominal_start','duration_quarters','played_start') if k in beside},**head,**hit}


def _set_hits(data,bar,hits):
    """Apply the submitted grid; every detail the grid does not show stays with its hit."""
    fields=type(hits[0]).model_fields if hits else ()
    submitted=defaultdict(deque)
    for h in hits:submitted[h.instrument,h.tick].append(h.model_dump(exclude_defaults=True))
    kept,removed=[],[]
    for h in bar['hits']:
        matches=submitted[h['instrument'],h['tick']]
        if not matches:
            removed.append(h);continue
        new=matches.popleft()
        kept.append({**{k:v for k,v in h.items() if k not in fields or k in new or not v},
                     **{k:v for k,v in new.items() if h.get(k)!=v}})
    added=[h for rest in submitted.values() for h in rest]
    if not added and kept==bar['hits']:return False
    if bar.get('engraved'):
        printed=[_printed_head(data,bar,h) for h in added]
        column=lambda h:(h.get('voice'),h.get('group_x'),h.get('nominal_start'))
        left={column(h) for h in [*kept,*bar.get('tie_continuations',[])]}
        if all(printed) and all(column(h) in left for h in removed):added=printed
        else:_draw_from_hits(bar)
    bar['hits']=kept+added
    return True


def _overflow(bars,indexes):
    rows=[]
    for i in indexes:
        limit=bar_ticks(bars[i])
        found=Counter(h['instrument'] for h in bars[i]['hits'] if h['tick']>=limit)
        rows.extend(dict(measure=i+1,instrument=name,count=count) for name,count in found.items())
    return rows


def _shown_reviews(bar,known):
    """The reviews the screen asks about; whole-score questions and the general scan note are not among them."""
    return [r for r in bar['review'] if not (bar.get('scan_geometry') and r.get('reason')==SCAN_REASON)
            and (not r.get('question') or r['question'] not in known)]


def _pass_bars(score_id,patch):
    """Clear one shared reason from many bars. Nothing else in the score changes."""
    with jobs.LOCK:
        if read(score_id)['revision']!=patch.revision:
            raise EditRefused('revision','다른 창에서 수정됐어요. 다시 불러와 주세요')
        data=score(score_id);bars=data['bars'];known={q['id'] for q in data.get('questions',[])};chosen=sorted(set(patch.pass_measures))
        if chosen[-1]>len(bars):raise ValueError('마디 번호를 확인해 주세요')
        found=[{r['reason'] for r in _shown_reviews(bars[n-1],known)} for n in chosen]
        if any(len(f)!=1 or f!=found[0] for f in found) or ALONE.search(next(iter(found[0]))):
            raise EditRefused('reviews','같은 이유 하나만 있는 마디가 아니어서 저장하지 않았어요')
        reason=next(iter(found[0]))
        for n in chosen:bars[n-1]['review']=[r for r in bars[n-1]['review'] if r['reason']!=reason]
        return snapshot(score_id,data,f'같은 이유 {len(chosen)}마디 넘김',patch.revision)


def _edit_bars(score_id,patch):
    """Edits from the review screen: one meter per bar, and nothing dropped without consent."""
    with jobs.LOCK:
        if read(score_id)['revision']!=patch.revision:
            raise EditRefused('revision','다른 창에서 수정됐어요. 다시 불러와 주세요')
        data=score(score_id);bars=data['bars'];labels=[]
        for i,b in enumerate(bars):b['number']=i+1
        if patch.bpm is not None and patch.bpm!=data['bpm']:
            data['bpm']=patch.bpm;labels.append(f'빠르기 {patch.bpm:g}')
        if patch.operation!='edit':
            _change_bar_count(data,patch)
            labels.append(f'{patch.measure+1}마디 추가' if patch.operation=='add' else f'{patch.measure}마디 삭제')
        elif patch.measure is not None or patch.hits is not None or patch.time_signature is not None:
            if patch.measure is None or not 1<=patch.measure<=len(bars):raise ValueError('마디 번호를 확인해 주세요')
            index=patch.measure-1;touched=set()
            if patch.hits is not None and _set_hits(data,bars[index],patch.hits):
                touched.add(index);labels.append(f'{patch.measure}마디 수정')
            if patch.time_signature is not None:
                scope=_signature_range(bars,index,patch.signature_scope or 'all')
                changed=[i for i in scope if bars[i]['time_signature']!=patch.time_signature]
                for i in changed:_set_signature(bars[i],patch.time_signature)
                touched.update(changed)
                if changed:
                    first,last=scope[0]+1,scope[-1]+1
                    labels.append(f"{first if first==last else f'{first}~{last}'}마디 박자 {patch.time_signature}")
            overflow=_overflow(bars,sorted(touched))
            if overflow and not patch.drop_overflow:
                raise EditRefused('overflow','박자보다 뒤에 있는 음이 빠져요',overflow=overflow)
            for i in {row['measure']-1 for row in overflow}:
                limit=bar_ticks(bars[i]);bars[i]['hits']=[h for h in bars[i]['hits'] if h['tick']<limit]
                _draw_from_hits(bars[i])
            if patch.reviewed:
                bars[index]['review']=[]
                if not touched:labels.append(f'{patch.measure}마디 확인')
        data['time_signature']=bars[0]['time_signature']
        return snapshot(score_id,data,' · '.join(labels) or '확인',patch.revision)


def edit(score_id,patch):
    if patch.pass_measures is not None:return _pass_bars(score_id,patch)
    if patch.model_fields_set & {'signature_scope','drop_overflow'}:return _edit_bars(score_id,patch)
    with jobs.LOCK:
        data=score(score_id)
        if patch.bpm is not None:data['bpm']=patch.bpm
        if patch.time_signature is not None:
            for b in data['bars']:
                if b['time_signature']!=patch.time_signature:b.pop('engraved',None)
                b['time_signature']=patch.time_signature
        if patch.operation=='add':
            _change_bar_count(data,patch,patch.time_signature)
        elif patch.operation=='delete':
            _change_bar_count(data,patch)
        elif patch.hits is not None:
            if not 1<=patch.measure<=len(data['bars']):raise ValueError('마디 번호를 확인해 주세요')
            bar=data['bars'][patch.measure-1]
            n,d=map(int,bar['time_signature'].split('/'))
            if any(h.tick>=n*16/d for h in patch.hits):raise ValueError('타격이 마디 길이를 벗어났어요')
            hits=[h.model_dump(exclude_defaults=True) for h in patch.hits]
            if bar.get('engraved'):
                # The grid submits only editable fields, even for a BPM-only save.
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
        if 'bars' not in payload['notation'] and 'bars' in _notation(data):
            # Saved before mixed meters were listed; only the new practice copy is completed.
            payload['notation']['bars']=_notation(data)['bars'];jobs.write_json(target/'events.json',payload)
        duration=sum(bar_ticks(b)*15/practice_bpm(b,data['bpm']) for b in data['bars'])
        jobs.write_json(target/'raw.json',dict(events=payload['events'],duration=duration))
        jobs.update(job_id,status='done',stage='done',progress=100,source_type='pdf',score_id=score_id,score_revision=revision,
                    title=state['title'],bpm=data['bpm'],first_beat=0,duration=duration,measure_count=len(data['bars']),
                    result=dict(musicxml=f'/api/jobs/{job_id}/score.musicxml',events=f'/api/jobs/{job_id}/events.json'))
        return update(score_id,confirmed=True,practice_job_id=job_id,backing_jobs=state.get('backing_jobs',[])+[job_id])


def ensure_deletable(root):
    try:practice.ensure_deletable(root)
    except ValueError as exc:
        if '읽을 수 없는' not in str(exc):raise
        raise ValueError('연주 점검 결과 중에 읽을 수 없는 파일이 있어서 지우지 않았어요. 파일은 그대로 두었어요') from exc


def rename(score_id,title):
    title=jobs.clean_title(title)
    with jobs.LOCK:
        state=update(score_id,title=title)
        for job_id in state.get('backing_jobs',[]):
            try:jobs.update(job_id,title=title)
            except FileNotFoundError:continue
        return state


def versions(score_id):
    """Confirmed copies, newest first."""
    with jobs.LOCK:
        state=read(score_id);rows=[]
        for job_id in reversed(state.get('backing_jobs',[])):
            try:job=jobs.read(job_id)
            except FileNotFoundError:continue
            rows.append(dict(job_id=job_id,confirmed_at=job.get('created_at'),revision=job.get('score_revision'),
                             measure_count=job.get('measure_count'),bpm=job.get('bpm'),current=job_id==state.get('practice_job_id')))
        return rows


def delete_version(score_id,job_id):
    with jobs.LOCK:
        state=read(score_id)
        if job_id not in state.get('backing_jobs',[]):raise FileNotFoundError('Version not found')
        try:jobs.read(job_id)
        except FileNotFoundError as exc:raise ValueError('이 버전의 파일을 읽을 수 없어서 지우지 않았어요') from exc
        ensure_deletable(jobs.folder(job_id))
        shutil.rmtree(jobs.folder(job_id))
        values=dict(backing_jobs=[x for x in state['backing_jobs'] if x!=job_id],
                    removed_jobs=state.get('removed_jobs',[])+[job_id])
        if state.get('practice_job_id')==job_id:
            left=[row['job_id'] for row in versions(score_id) if row['job_id']!=job_id]
            values.update(practice_job_id=left[0] if left else None,confirmed=False)
        return update(score_id,**values)


CHECKS={}


def _checks(score_id,revision):
    """How many bars the review screen will ask about, and unanswered whole-score questions."""
    key=score_id,revision
    if key not in CHECKS:
        data=score(score_id,revision);questions=data.get('questions',[]);known={q['id'] for q in questions}
        count=sum(bool(_shown_reviews(b,known)) for b in data['bars'])
        CHECKS[key]=count,sum(not q.get('answer') for q in questions)
    return CHECKS[key]


def _last_practice(job_ids):
    last=None
    for job_id in job_ids:
        for path in (practice_log.LOGS/job_id).glob('*.json'):
            try:row=practice_log.read(path)
            except FileNotFoundError:continue
            if row.get('kind')=='practice' and (last is None or row['date']>last['date']):
                last=dict(date=row['date'],ok_ratio=row['ok_ratio'])
    return last


def job_title(state):
    return state.get('title') or f"{str(state.get('created_at') or '')[:16].replace('T',' ')} 채보"


def library():
    """PDF and recorded scores in one list, one row each, most recently used first."""
    rows=[]
    with jobs.LOCK:
        for _,state in records(SCORES.glob('*/state.json'),FIELDS,statuses=SCORE_STATUSES):
            row=dict(id=state['id'],kind='pdf',title=str(state.get('title') or 'PDF 악보'),updated_at=state['updated_at'],
                     measure_count=state.get('measure_count'),bpm=state.get('bpm'),progress=state.get('progress'),
                     error=state.get('error'),review_count=0,question_count=0,revision=state['revision'],
                     job_id=None,versions=len(state.get('backing_jobs',[])),retry=False)
            if state['status'] in ACTIVE:row['status']='reading'
            elif state['status']=='failed':
                row.update(status='failed',retry=(folder(state['id'])/'source.pdf').is_file())
            else:
                job_id=state.get('practice_job_id')
                try:row['job_id']=jobs.read(job_id)['id'] if job_id else None
                except FileNotFoundError:pass
                try:row['review_count'],row['question_count']=_checks(state['id'],state['revision'])
                except (OSError,ValueError,KeyError,TypeError):
                    row.update(status='failed',error='저장된 악보 파일을 읽을 수 없어요')
                else:
                    row['status']=('ready' if state.get('confirmed') and row['job_id'] else 'changed' if row['job_id']
                                   else 'review' if row['review_count'] or row['question_count'] else 'ready')
            row['last_practice']=_last_practice([*state.get('backing_jobs',[]),*state.get('removed_jobs',[])])
            rows.append(row)
        for _,state in records(jobs.JOBS.glob('*/state.json'),jobs.FIELDS,statuses=JOB_STATUSES):
            if state.get('score_id') or state.get('source_type')=='pdf':continue
            rows.append(dict(id=state['id'],kind='audio',title=job_title(state),
                             updated_at=str(state.get('updated_at') or state.get('created_at') or ''),
                             measure_count=state.get('measure_count'),bpm=state.get('bpm'),progress=state.get('progress'),
                             error=state.get('error'),review_count=0,question_count=0,revision=state.get('revision'),
                             job_id=state['id'] if state['status']=='done' else None,versions=0,
                             status='reading' if state['status'] in ACTIVE else 'failed' if state['status']=='failed' else 'ready',
                             retry=jobs.can_retry(state),last_practice=_last_practice([state['id']])))
    return sorted(rows,key=lambda r:max(r['updated_at'],(r['last_practice'] or {}).get('date','')),reverse=True)


def practice_references():
    """Scores to practise: a PDF score appears once, as its latest confirmed copy."""
    rows,copies=[],defaultdict(list)
    with jobs.LOCK:
        for _,state in records(jobs.JOBS.glob('*/state.json'),jobs.FIELDS,statuses=JOB_STATUSES):
            if state['status']!='done':continue
            if state.get('score_id'):copies[state['score_id']].append(state)
            else:rows.append((state,0))
        for score_id,states in copies.items():
            try:current=read(score_id).get('practice_job_id')
            except FileNotFoundError:current=None
            newest=next((s for s in states if s['id']==current),None) or max(states,key=lambda s:str(s.get('created_at') or ''))
            rows.append((newest,len(states)))
    rows.sort(key=lambda row:str(row[0].get('created_at') or ''),reverse=True)
    return [dict(id=s['id'],kind='PDF 악보' if s.get('source_type')=='pdf' else '앱이 만든 악보',title=job_title(s),
                 score_id=s.get('score_id'),bpm=s.get('bpm'),versions=count) for s,count in rows]


def delete(score_id):
    with jobs.LOCK:
        state=read(score_id)
        if state['status'] in ACTIVE:raise ValueError('가져오기가 끝난 뒤 삭제해 주세요')
        for job_id in state.get('backing_jobs',[]):
            try:jobs.read(job_id)
            except FileNotFoundError as exc:raise ValueError('읽을 수 없는 기준 악보가 있어 삭제할 수 없어요') from exc
            ensure_deletable(jobs.folder(job_id))
        for job_id in state.get('backing_jobs',[]):shutil.rmtree(jobs.folder(job_id))
        shutil.rmtree(folder(score_id))
