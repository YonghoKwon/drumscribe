"""Run a verification server with its own jobs; never touch a user's queue."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime

if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,required=True)
    p.add_argument('--job-root',required=True)
    a=p.parse_args()
    if a.port==8000:
        p.error('Verification server must not use user port 8000')
    target=Path(a.job_root).resolve()
    if not target.is_relative_to(runtime.VAR.resolve()):
        p.error('Verification data must stay under this checkout var/')
    from backend.app.jobs import service
    from backend.app.scores import service as scores
    service.JOBS=target/'jobs'
    service.UPLOADS=target/'uploads'
    scores.SCORES=target/'scores'
    from backend.app.practice import log as practice_log
    practice_log.LOGS=target/'practice-log'
    from backend.app.practice import recordings
    recordings.ROOT=target/'practice-audio'
    scores.SCORES.mkdir(parents=True,exist_ok=True)
    service.JOBS.mkdir(parents=True,exist_ok=True)
    service.UPLOADS.mkdir(parents=True,exist_ok=True)
    import uvicorn
    uvicorn.run('backend.app.main:app',host='127.0.0.1',port=a.port)
