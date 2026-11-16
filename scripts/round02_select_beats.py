"""Compare tempo candidates on the frozen selection half; never use holdout."""
import hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.beats import track
from evaluation.cache import cache_directory
rows=[]
drums=json.loads((runtime.ROOT/'evaluation/datasets/drums_only.json').read_text())
tempos={x['performance']:x['bpm'] for x in drums['tracks']}
for name in ('drums_only','band_mix'):
    manifest=json.loads((runtime.ROOT/f'evaluation/datasets/{name}.json').read_text())
    for item in manifest['tracks']:
        if int(hashlib.sha256(item['performance'].encode()).hexdigest(),16)%2:
            continue
        raw=json.loads((cache_directory(manifest,name)/(item['id']+'.json')).read_text())
        path=runtime.ROOT/item['audio']
        if name=='band_mix':
            path=runtime.VAR/'evaluation'/manifest['cache_set']/item['id']/'drums.wav'
        before=track(path,method='librosa')
        from backend.app.pipeline.beats import drum_grid
        import soundfile as sf
        a,sr=sf.read(path,dtype='float32',always_2d=True)
        after=drum_grid(raw['events'],len(a)/sr,before['bpm'],audio=a.mean(1),sr=sr)
        refined=drum_grid(raw['events'],len(a)/sr,before['bpm'],audio=a.mean(1),sr=sr,allow_octaves=False)
        bpm=tempos[item['performance']]
        rows.append({'set':name,'id':item['id'],'reference_bpm':bpm,'librosa':before['bpm'],'drum_grid':after['bpm'],'drum_refine':refined['bpm']})
        print(name,item['id'],bpm,before['bpm'],after['bpm'],flush=True)
# Lv1 is authorized development data; only numeric aggregates leave var/real.
p=runtime.VAR/'real/shutdown'
local=json.loads((p/'lv1/baseline/result.json').read_text())
candidate=json.loads((p/'lv1/beat-candidate.json').read_text())
ref=json.loads((p/'lv1.reference.json').read_text(encoding='utf-8'))
refined=track(p/'lv1/baseline/separated/drums.wav',local['raw']['events'],method='drum-refine')
rows.append({'set':'real_lv1','reference_bpm':ref['bpm'],'librosa':local['beat']['bpm'],'drum_grid':candidate['bpm'],'drum_refine':refined['bpm']})
errors={method:sum(abs(x[method]/x['reference_bpm']-1) for x in rows)/len(rows) for method in ('librosa','drum_grid','drum_refine')}
result={'selection_only':True,'rows':rows,'mean_absolute_relative_error':errors,'chosen':min(errors,key=errors.get)}
(runtime.ROOT/'docs/verification/round-02-tempo-selection.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result),flush=True)
