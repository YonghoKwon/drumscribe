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
