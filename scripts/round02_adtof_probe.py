"""Validate the optional detector with real pinned weights, not model mocks."""
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.pipeline.candidates import adtof_events,ADTOF_THRESHOLDS
from backend.app.pipeline.transcribe import inference_signature
manifest=json.loads((runtime.ROOT/'evaluation/datasets/drums_only.json').read_text())
item=manifest['tracks'][0]
source=runtime.ROOT/item['audio']
cached=json.loads((runtime.VAR/'review-b/adtof/drums_only'/(item['id']+'.json')).read_text())
assert cached['input_sha256']==hashlib.sha256(source.read_bytes()).hexdigest()
events=adtof_events(source)
core=lambda es:sorted((e['onset'],e['instrument'],e['velocity']) for e in es)
assert core(events)==core(cached['events'])
assert inference_signature('hybrid')['strategy']=='peak08'
assert inference_signature('overlap_hybrid')['strategy']=='overlap'
result={'real_weights_strict_load':True,'source_id':item['id'],'actual_event_count':len(events),'matches_frozen_review_b':True,
        'upstream_thresholds':ADTOF_THRESHOLDS,'disabled_hybrid_returns_peak08':True,'disabled_overlap_hybrid_returns_overlap':True}
(runtime.ROOT/'docs/verification/round-02-adtof-probe.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
