"""Load persisted records without rewriting unreadable data."""
import json
import logging


logger = logging.getLogger(__name__)
ACTIVE = ('uploading', 'queued', 'running')
JOB_STATUSES = (*ACTIVE, 'done', 'failed')
SCORE_STATUSES = (*ACTIVE, 'ready', 'failed')


def invalid_record(path):
    logger.warning('Ignoring unreadable record %s', path)
    return FileNotFoundError(path)


def read_record(path, fields, *, statuses=None):
    try:
        row = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(row, dict) or any(type(row.get(name)) is not kind for name, kind in fields.items()):
            raise ValueError('Missing or invalid record fields')
        if statuses is not None and row.get('status') not in statuses:
            raise ValueError('Invalid record status')
    except (OSError, ValueError) as exc:
        raise invalid_record(path) from exc
    return row


def records(paths, fields, *, statuses=None):
    for path in paths:
        try:
            row = read_record(path, fields, statuses=statuses)
        except FileNotFoundError:
            continue
        yield path, row
