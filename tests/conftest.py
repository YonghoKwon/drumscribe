# Initialize repository-local cache paths before third-party libraries load.
from backend.app import runtime
import pytest


@pytest.fixture(scope='module')
def client(tmp_path_factory):
    from fastapi.testclient import TestClient
    from backend.app.jobs import service
    from backend.app.main import app
    root = tmp_path_factory.mktemp('api')
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(service,'JOBS',root/'jobs')
        patch.setattr(service,'UPLOADS',root/'uploads')
        service.JOBS.mkdir()
        service.UPLOADS.mkdir()
        with TestClient(app, base_url='http://127.0.0.1') as connection:
            yield connection


@pytest.fixture(scope='session', autouse=True)
def no_real_recordings(tmp_path_factory):
    """No test, nor an app started by one, touches the recordings kept on this PC."""
    from backend.app.practice import recordings
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(recordings, 'ROOT', tmp_path_factory.mktemp('practice-audio'))
        yield


@pytest.fixture(autouse=True)
def own_recordings(no_real_recordings, monkeypatch, tmp_path_factory):
    from backend.app.practice import recordings
    monkeypatch.setattr(recordings, 'ROOT', tmp_path_factory.mktemp('practice-audio'))
