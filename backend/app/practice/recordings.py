"""The last few tempo check recordings, kept on this PC.

One recording is `<id>.<extension>` and `<id>.json`. The JSON is written last and
in one step, so a recording without it is unfinished and is never listed. Only
files with those names in this folder are ever removed.
"""
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
import shutil
import threading
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from backend.app import runtime
from backend.app.state import read_record

KEEP = 5
ROOT = runtime.VAR / 'practice-audio'
LOCK = threading.Lock()
ID = re.compile('[0-9a-f]{32}')
OURS = re.compile(r'([0-9a-f]{32})\.(?:wav|mp3|m4a|mp4|flac|ogg|aac|webm|part|tmp)')
MEDIA = {'.wav': 'audio/wav', '.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.mp4': 'audio/mp4', '.flac': 'audio/flac',
         '.ogg': 'audio/ogg', '.aac': 'audio/aac', '.webm': 'audio/webm'}
router = APIRouter(prefix='/api/practice-recordings')
logger = logging.getLogger(__name__)


def _read(recording_id):
    """(record, sound file); FileNotFoundError unless both are whole."""
    if not ID.fullmatch(recording_id or ''):
        raise FileNotFoundError(recording_id)
    row = read_record(ROOT / f'{recording_id}.json', {'id': str, 'date': str, 'name': str, 'extension': str, 'settings': dict})
    path = ROOT / f'{recording_id}{row["extension"]}'
    if row['id'] != recording_id or row['extension'] not in MEDIA or not path.is_file():
        raise FileNotFoundError(recording_id)
    return row, path


def _rows():
    """Newest first."""
    rows = []
    for path in ROOT.glob('*.json'):
        try:
            rows.append(_read(path.stem)[0])
        except FileNotFoundError:
            continue
    return sorted(rows, key=lambda row: row['date'], reverse=True)


def _write(row):
    temporary = ROOT / f'{row["id"]}.tmp'
    temporary.write_text(json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')
    temporary.replace(ROOT / f'{row["id"]}.json')


def _remove(recording_id):
    """Unlist first: a sound still being played may refuse to go until the next sweep."""
    (ROOT / f'{recording_id}.json').unlink(missing_ok=True)
    for path in ROOT.glob(f'{recording_id}.*'):
        if OURS.fullmatch(path.name):
            _unlink(path)


def _unlink(path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning('Could not remove %s yet', path)


def _sweep():
    for path in ROOT.glob('*'):
        match = OURS.fullmatch(path.name)
        if match and (path.suffix in ('.part', '.tmp') or not (ROOT / f'{match[1]}.json').exists()):
            _unlink(path)


def sweep():
    """Left unfinished by a server that stopped."""
    with LOCK:
        try:
            _sweep()
        except OSError:
            logger.exception('Could not tidy the kept recordings')


def keep(recording_id, stream, extension, name, settings):
    """Keep one recording and drop the oldest beyond KEEP. The same id is kept once."""
    if not ID.fullmatch(recording_id) or extension not in MEDIA:
        raise ValueError(recording_id)
    with LOCK:
        try:
            _read(recording_id)
        except FileNotFoundError:
            pass
        else:
            return
        ROOT.mkdir(parents=True, exist_ok=True)
        part = ROOT / f'{recording_id}.part'
        try:
            with part.open('wb') as output:
                shutil.copyfileobj(stream, output, 1024 * 1024)
            part.replace(ROOT / f'{recording_id}{extension}')
            _write({'id': recording_id, 'date': datetime.now(timezone.utc).isoformat(), 'name': name[:200],
                    'extension': extension, 'settings': settings})
        except BaseException:
            _remove(recording_id)
            raise
        others = [row['id'] for row in _rows() if row['id'] != recording_id]
        for old in others[KEEP - 1:]:
            try:
                _remove(old)
            except OSError:
                logger.exception('Could not remove an old recording')
        _sweep()


def copy_out(recording_id, folder):
    """A private copy to analyse, so that dropping the recording meanwhile does no harm."""
    with LOCK:
        row, path = _read(recording_id)
        return Path(shutil.copyfile(path, Path(folder) / ('source' + row['extension'])))


def extension_of(recording_id):
    with LOCK:
        return _read(recording_id)[0]['extension']


def remember(recording_id, settings):
    """The settings of the latest analysis, to go on from when the record is opened."""
    with LOCK:
        row, _ = _read(recording_id)
        _write({**row, 'settings': settings})


def remove(recording_id):
    if ID.fullmatch(recording_id or ''):
        with LOCK:
            _remove(recording_id)


def new_id():
    return uuid.uuid4().hex


@router.get('')
def listing():
    with LOCK:
        return _rows()


def _found(recording_id):
    try:
        with LOCK:
            return _read(recording_id)
    except FileNotFoundError:
        raise HTTPException(404, '녹음이 남아 있지 않아요')


@router.get('/{recording_id}')
def one(recording_id: str):
    return _found(recording_id)[0]


@router.get('/{recording_id}/audio')
def audio(recording_id: str):
    row, path = _found(recording_id)
    return FileResponse(path, media_type=MEDIA[row['extension']], headers={'Cache-Control': 'private, no-cache'})


@router.delete('/{recording_id}', status_code=204)
def delete(recording_id: str):
    _found(recording_id)
    remove(recording_id)
