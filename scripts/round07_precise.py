"""Same-audio current default /practice inference, serialized and cached locally."""
import json,os,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_pdf_eval import DEVELOPMENT,write,digest
from scripts.round07_live_prepare import stem,OUT,read


def precise_for(song,level):
    os.environ['DRUMSCRIBE_TRANSCRIBER']='original'
    from backend.app.pipeline.transcribe import transcribe,inference_signature
    source=stem(song,level);dest=OUT/song/f'lv{level}';target=dest/'current-precise-raw.json'
    identity=dict(audio_sha256=digest(source),inference=inference_signature())
    if target.exists():
        data=read(target);assert data['identity']==identity,'Current same-audio inference cache identity mismatch';return target
    # Never run a second GPU inference beside the user's server or our HTTP
    # practice queue. Merely loaded GPU models do not count as active jobs.
    for root in (Path('C:/Project/drumscribe/var/jobs'),runtime.VAR/'qa/round07/acceptance/api/jobs'):
        active=[]
        for path in [*root.glob('*/state.json'),*root.glob('*/practice/*/state.json')]:
            if read(path)['status'] in ('queued','running','uploading'):active.append(str(path))
        if active:raise RuntimeError('GPU work is already pending; do not overlap: '+str(len(active)))
    started=time.perf_counter();performance=transcribe(source)
    write(target,dict(identity=identity,raw=performance,seconds=time.perf_counter()-started))
    print(song,level,'same-audio current precise',round(time.perf_counter()-started,3),'seconds',len(performance['events']),'events',flush=True)
    return target


if __name__=='__main__':
    if sys.argv[1:]!=['--development']:raise SystemExit('Confirmation must go through the frozen E runner')
    for pair in DEVELOPMENT:precise_for(*pair)
