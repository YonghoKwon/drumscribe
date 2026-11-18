from fastapi.testclient import TestClient
from backend.app.main import app


def test_frontend_files_must_be_revalidated():
    with TestClient(app,base_url='http://127.0.0.1') as client:
        for path in ('/live.html','/live.css','/live.js'):
            response=client.get(path)
            assert response.status_code==200
            assert response.headers['cache-control']=='no-cache'
