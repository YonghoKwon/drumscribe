from backend.app import runtime
from backend.app.api.routes import router
from backend.app.scores.routes import router as scores_router
from backend.app.practice.log import router as practice_log_router
from backend.app.practice.beat_routes import router as beat_check_router
from backend.app.practice import beat_check, recordings
from backend.app.jobs import service
from backend.app.api.limits import RequestLimits
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
import json
import mimetypes
import logging

# Windows' registry can label .mjs as text/plain. ES modules and Worklets
# require a JavaScript MIME type. This changes this Python process only.
mimetypes.add_type('text/javascript','.mjs')


@asynccontextmanager
async def lifespan(app):
    from backend.app.scores.service import recover
    from backend.app.pipeline import separate, transcribe
    for pipeline in (transcribe, separate):
        try:
            pipeline.model()
        except Exception:
            # Other app features can still run. Audio jobs retry the same loader.
            logging.getLogger(__name__).exception("Could not preload %s", pipeline.__name__)
    recover()
    beat_check.sweep()
    recordings.sweep()
    service.start()
    yield
    service.stop()


app = FastAPI(title='drumscribe',version=json.loads((runtime.ROOT/'package.json').read_text(encoding='utf-8'))['version'],lifespan=lifespan)
app.add_middleware(RequestLimits)


@app.get('/health')
def health():
    config = json.loads((runtime.ROOT/'docs/runtime-config.json').read_text(encoding='utf-8'))
    return {'status':'ok','transcriber':config['transcriber'],'beat_tracker':config['beat_tracker'],'notation':'xml.etree'}


app.include_router(router)
app.include_router(scores_router)
app.include_router(practice_log_router)
app.include_router(beat_check_router)
app.include_router(recordings.router)


class RevalidatingStaticFiles(StaticFiles):
    """Make browsers (notably iOS Safari) revalidate app files after each deploy."""
    def file_response(self,*args,**kwargs):
        response=super().file_response(*args,**kwargs)
        response.headers['Cache-Control']='no-cache'
        return response


if (runtime.ROOT/'dist/index.html').is_file():
    app.add_api_route('/app',lambda:RedirectResponse('/app/'),include_in_schema=False)
    app.mount('/app',RevalidatingStaticFiles(directory=runtime.ROOT/'dist',html=True),name='app')
app.mount('/',RevalidatingStaticFiles(directory=runtime.ROOT/'frontend',html=True),name='frontend')
