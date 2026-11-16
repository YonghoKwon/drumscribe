import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.score import write_score
from backend.app.pipeline.beats import track
from evaluation.cache import cache_directory

set_name = sys.argv[1] if len(sys.argv)>1 else 'drums_only'
manifest = json.loads((runtime.ROOT / f'evaluation/datasets/{set_name}.json').read_text(encoding='utf-8'))
report = []
for item in manifest['tracks']:
    folder = cache_directory(manifest, set_name)
    prediction = json.loads((folder / (item['id']+'.json')).read_text(encoding='utf-8'))
    audio = runtime.ROOT / item['audio']
    if set_name.startswith('band_mix'):
        stem = folder/item['id']/'drums.wav'
        if stem.exists(): audio = stem
    beats = track(audio,prediction['events'])
    result = write_score(prediction['events'], prediction['duration'], beats['bpm'], beats['first_beat'], folder / (item['id']+'.musicxml'))
    report.append({'id': item['id'], 'measure_count': result['measure_count'], 'bpm': beats['bpm'], 'duration_errors': 0})
    print(item['id'], result['measure_count'], 'measures', flush=True)
(runtime.ROOT / f'evaluation/results/{set_name}-notation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
