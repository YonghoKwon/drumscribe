import json
from pathlib import Path

import pytest

from backend.app.jobs import service


@pytest.mark.parametrize('temporary', [True, False])
def test_atomic_job_update_on_windows(tmp_path, monkeypatch, temporary):
    path = tmp_path / 'state.json'
    path.write_text('{}', encoding='utf-8')
    replace = Path.replace
    attempts = []

    def sharing_violation(source, target):
        assert target == path
        assert path.read_text(encoding='utf-8') == '{}'
        attempts.append(source)
        if temporary and len(attempts) == 3:
            return replace(source, target)
        blocked = PermissionError('busy')
        blocked.winerror = 5
        raise blocked

    monkeypatch.setattr(Path, 'replace', sharing_violation)
    if temporary:
        service.write_json(path, {'stage': 'queued'})
        assert json.loads(path.read_text(encoding='utf-8')) == {'stage': 'queued'}
        assert len(attempts) == 3
    else:
        with pytest.raises(PermissionError):
            service.write_json(path, {'stage': 'queued'})
        assert len(attempts) == 5
        assert path.read_text(encoding='utf-8') == '{}'
