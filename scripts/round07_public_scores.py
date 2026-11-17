"""Render frozen public prediction caches in this checkout; no GPU inference."""
from pathlib import Path
import json,shutil,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from evaluation.cache import cache_directory
from backend.app.notation.score import write_score,measure_errors
from backend.app.pipeline.beats import track
from scripts.round07_pdf_eval import write,digest


def main():
    rows=[]
    for name in ('drums_only','band_mix'):
        manifest=json.loads((runtime.ROOT/f'evaluation/datasets/{name}.json').read_text(encoding='utf-8'))
        target=cache_directory(manifest,name);upstream=Path('C:/Project/drumscribe')/target.relative_to(runtime.ROOT)
        shutil.copytree(upstream,target,dirs_exist_ok=True)
        for item in manifest['tracks']:
            data=json.loads((target/(item['id']+'.json')).read_text(encoding='utf-8'))
            audio=runtime.ROOT/item['audio'];stem=target/item['id']/'drums.wav'
            if name=='band_mix' and stem.exists():audio=stem
            beats=track(audio,data['events']);xml=target/(item['id']+'.musicxml')
            result=write_score(data['events'],data['duration'],beats['bpm'],beats['first_beat'],xml)
            errors=measure_errors(xml);assert not errors
            rows.append(dict(set=name,id=item['id'],measures=result['measure_count'],errors=len(errors)))
        print(name,len(manifest['tracks']),'scores duration errors 0',flush=True)
    write(runtime.VAR/'qa/round07/public-notation.json',rows)


if __name__=='__main__':main()
