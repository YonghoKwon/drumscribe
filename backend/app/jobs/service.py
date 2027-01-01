from backend.app import runtime
from backend.app.state import ACTIVE, JOB_STATUSES, read_record, records
from backend.app.notation.score import write_score
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
import shutil
import threading
import time
import unicodedata
import uuid

JOBS = runtime.VAR / 'jobs'
UPLOADS = runtime.VAR / 'uploads'
JOBS.mkdir(parents=True,exist_ok=True)
UPLOADS.mkdir(parents=True,exist_ok=True)
LOCK = threading.RLock()
EXECUTOR = None
MAX_PENDING = 4
PENDING = set()
FIELDS = {'id': str, 'status': str}
PRACTICE_FIELDS = {**FIELDS, 'job_id': str}


class QueueFull(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def folder(job_id):
    if not re.fullmatch(r'[0-9a-f]{32}',job_id):
        raise FileNotFoundError('Job not found')
    return JOBS / job_id


def write_json(path, value):
    temporary = Path(str(path)+'.tmp')
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # Windows can briefly deny an atomic replace while a reader holds the file.
    for delay in (0.01, 0.02, 0.04, 0.08, None):
        try:
            temporary.replace(path)
            return
        except PermissionError as error:
            if delay is None or getattr(error, 'winerror', None) not in (5, 32, 33):
                raise
            time.sleep(delay)


def discard(path):
    """Remove a working copy. A locked file never costs the user a finished result; start() sweeps it later."""
    for delay in (0.05, 0.1, 0.2, None):
        try:
            shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
            return True
        except FileNotFoundError:
            return True
        except OSError:
            if delay is None:
                logging.getLogger(__name__).warning('Could not remove a working copy', exc_info=True)
                return False
            time.sleep(delay)


def read(job_id):
    with LOCK:
        return read_record(folder(job_id)/'state.json', FIELDS, statuses=JOB_STATUSES)


def update(job_id, **values):
    with LOCK:
        state = read(job_id)
        state.update(values,updated_at=now())
        write_json(folder(job_id)/'state.json',state)
        return state


def clean_title(value):
    """A display name only: it is never used as a path."""
    title = ''.join(ch for ch in unicodedata.normalize('NFC', value)
                    if unicodedata.category(ch) not in ('Cc', 'Cs', 'Zl', 'Zp')).strip()
    if not any(ch.isprintable() and not ch.isspace() for ch in title):
        raise ValueError('이름을 넣어 주세요')
    if len(title) > 160:
        raise ValueError('이름은 160자까지 쓸 수 있어요')
    return title


def owned_source(state):
    """The uploaded original this state file says it owns, never a guess from the folder."""
    name = state.get('source')
    if isinstance(name, str) and re.fullmatch(re.escape(state['id']) + r'\.[a-z0-9]{1,5}', name):
        return UPLOADS / name
    return None


def discard_source(job_id):
    with LOCK:
        state = read(job_id)
        path = owned_source(state)
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            return  # Still recorded, so the next start tries again.
        state['source'] = None
        write_json(folder(job_id)/'state.json', state)


def can_retry(state):
    path = owned_source(state)
    return state['status'] == 'failed' and path is not None and path.is_file()


def retry(job_id):
    with LOCK:
        state = read(job_id)
        if not can_retry(state):
            raise ValueError('녹음 파일이 남아 있지 않아요. 파일을 다시 골라 주세요')
        if len(PENDING) >= MAX_PENDING:
            raise QueueFull('앞선 작업이 끝난 뒤 다시 시도해 주세요')
        PENDING.add(job_id)
        try:
            update(job_id, error=None)
            submit(job_id, owned_source(state))
        except BaseException:
            release(job_id)
            raise
        return read(job_id)


def start():
    global EXECUTOR
    # Interrupted work is never presented as still running after a restart.
    for pattern, fields in (('*/state.json', FIELDS), ('*/practice/*/state.json', PRACTICE_FIELDS)):
        for state_path, state in records(JOBS.glob(pattern), fields, statuses=JOB_STATUSES):
            unfinished_upload = state['status'] == 'uploading'
            if state['status'] in ACTIVE:
                state.update(status='failed',error='Server restarted before this job finished. Upload again.',updated_at=now())
                write_json(state_path,state)
            if state.get('source') and 'job_id' not in state and (unfinished_upload or state['status'] == 'done'):
                discard_source(state['id'])
    for pattern in ('source.*', 'decoded.wav'):
        for leftover in JOBS.glob('*/practice/*/' + pattern):
            discard(leftover)
    EXECUTOR = ThreadPoolExecutor(max_workers=1,thread_name_prefix='drumscribe')


def stop():
    global EXECUTOR
    if EXECUTOR:
        EXECUTOR.shutdown(wait=True)
        EXECUTOR = None


def create(mode, extension, title=None):
    with LOCK:
        if len(PENDING) >= MAX_PENDING:
            raise QueueFull('At most 4 uploads or analyses may be pending. Try again later.')
        job_id, destination = _create(mode, extension, title)
        PENDING.add(job_id)
        update(job_id, source=destination.name)
        return job_id, destination


def release(job_id):
    with LOCK:
        PENDING.discard(job_id)


def _create(mode, extension, title=None):
    job_id = uuid.uuid4().hex
    target = folder(job_id)
    target.mkdir()
    state = {'id':job_id,'status':'uploading','stage':'uploading','progress':0,
             'mode':mode,'created_at':now(),'updated_at':now(),'revision':0,'error':None}
    if title:
        # Display name only: never used as a path.
        state['title'] = ''.join(ch for ch in Path(str(title)).name if ch.isprintable())[:120]
    write_json(target/'state.json',state)
    return job_id, UPLOADS/(job_id+extension)


def submit(job_id, source):
    if EXECUTOR is None:
        raise RuntimeError('Job executor is not running')
    update(job_id,status='queued',stage='queued',progress=5)
    EXECUTOR.submit(process,job_id,source)


def notation(job_id, bpm, first_beat, notation_start=None):
    with LOCK:
        target = folder(job_id)
        raw = json.loads((target/'raw.json').read_text(encoding='utf-8'))
        state = read(job_id)
        window = state.get('notation_window')
        events = raw['events']
        duration = raw['duration']
        notation_start = state.get('notation_start') if notation_start is None else notation_start
        score_first = first_beat
        if window:
            start = window['start'] if notation_start is None else notation_start
            events = [e for e in events if start <= e['onset'] < window['end']]
            duration = window['end']
        elif notation_start is not None:
            events = [e for e in events if e['onset'] >= notation_start]
        if notation_start is not None:
            import math
            bar = 240/bpm
            score_first += math.floor((notation_start-first_beat)/bar+1e-9)*bar
            while score_first < 0: score_first += bar
        temporary = target/'score-next.musicxml'
        grid = write_score(events,duration,bpm,score_first,temporary)
        grid['outside_playing_passage_events'] = len(raw['events'])-len(events)
        temporary.replace(target/'score.musicxml')
        write_json(target/'events.json',{'analysis':{k:v for k,v in raw.items() if k!='events'},
                                        'raw_events':raw['events'],
                                        'events':grid.pop('events'),'notation':grid})
        state = read(job_id)
        return update(job_id,bpm=bpm,first_beat=first_beat,notation_start=notation_start,revision=state['revision']+1,
                      measure_count=grid['measure_count'],omitted_events=grid['omitted_events'],
                      omitted_by_instrument=grid['omitted_by_instrument'],
                      merged_events=grid['merged_events'])


LISTEN_LOCK = threading.Lock()
LISTEN_SOURCES = {'original': 'decoded.wav', 'drums': 'separated/drums.wav'}


def listen(job_id, which):
    """Return a compact playback copy, made on first request and then reused."""
    import subprocess
    if which not in LISTEN_SOURCES:
        raise FileNotFoundError('Audio not found')
    target = folder(job_id)
    source = target / LISTEN_SOURCES[which]
    output = target / f'listen-{which}.m4a'
    with LISTEN_LOCK:
        if output.exists():
            return output
        if not source.exists():
            raise FileNotFoundError('Audio not found')
        temporary = target / f'listen-{which}.tmp.m4a'
        command = [runtime.FFMPEG,'-nostdin','-hide_banner','-loglevel','error','-y',
                   '-protocol_whitelist','file,pipe','-i',str(source),'-vn','-c:a','aac','-b:a','128k',
                   '-movflags','+faststart',str(temporary)]
        result = subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=120)
        if result.returncode:
            temporary.unlink(missing_ok=True)
            raise ValueError('Playback audio could not be prepared')
        temporary.replace(output)
        return output


def process(job_id, source):
    started = time.perf_counter()
    try:
        from backend.app.pipeline.audio import decode
        from backend.app.pipeline.transcribe import transcribe
        from backend.app.pipeline.beats import track
        target = folder(job_id)
        update(job_id,status='running',stage='decoding',progress=10)
        decoded = decode(source,target/'decoded.wav')
        audio = decoded
        mode = read(job_id)['mode']
        if mode in ('auto', 'band'):
            from backend.app.pipeline.separate import separate
            update(job_id,stage='separating',progress=25)
            stem, decision = separate(decoded,target/'separated',return_evidence=True)
            # FIX-B(a): the safe default always uses the separated drums.
            # Retain the former classifier only as diagnostic evidence.
            decision = {**decision, 'diagnostic_mode': decision['selected_mode'],
                        'selected_mode': 'band', 'policy': 'always_separate',
                        'reason': 'Default separation; drum-only fast path requires explicit opt-in'}
            selected = 'band'
            update(job_id,selected_mode=selected,mode_decision=decision)
            audio = stem if selected == 'band' else decoded
        else:
            update(job_id,selected_mode='drums',mode_decision={'reason':'manual override'})
        update(job_id,stage='transcribing',progress=50)
        raw = transcribe(audio)
        raw['analysis_completed_at'] = now()
        write_json(target/'raw.json',raw)
        update(job_id,stage='tracking_beats',progress=80)
        beat = track(audio,raw['events'])
        update(job_id,stage='notating',progress=90,beat_tracker=beat['tracker'],
               manual_first_beat=beat['manual_first_beat'],duration=raw['duration'],
               beat_analysis=beat,
               notation_window=({'start':beat['performance_start'], 'end':beat['performance_end']}
                                if 'performance_start' in beat else None))
        notation(job_id,beat['bpm'],beat['first_beat'])
        update(job_id,status='done',stage='done',progress=100,elapsed_seconds=time.perf_counter()-started,
               result={'musicxml':f'/api/jobs/{job_id}/score.musicxml','events':f'/api/jobs/{job_id}/events.json'})
        discard_source(job_id)
    except Exception as exc:
        # URL queries can contain credentials from a downstream download error.
        message = re.sub(r'https?://\S+','[remote resource]',str(exc))[:400]
        update(job_id,status='failed',error=f'{type(exc).__name__}: {message}',elapsed_seconds=time.perf_counter()-started)
    finally:
        release(job_id)
