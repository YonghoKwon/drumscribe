"""Record review scope and reproducible regression evidence, without source media."""
import json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime

read=lambda p:json.loads(p.read_text(encoding='utf-8'))
status=subprocess.check_output(['git','diff','main','--name-status'],text=True).splitlines()
commands=read(runtime.ROOT/'docs/verification/round-02-fix-commands.json')
proof=read(runtime.VAR/'real/fix-protection.json')
report={'scope':'main..feat/round-02-real-songs, including FIX-B/FIX-A',
        'base':subprocess.check_output(['git','rev-parse','main'],text=True).strip(),
        'reviewed_head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        'changed_paths':status,
        'review_dimensions':['requirements1-8','protected paths and data selection','invalid/long/concurrent uploads','size/duration/path limits','LAN origin and host restrictions','model cache integrity','routing/tempo/notation coverage','README commands and artifact contents'],
        'findings':[
            {'id':'tempo-empty-search','before':'30/300 BPM drum-refine max(empty candidates) ValueError','after':'manual grid fallback; both regression cases pass'},
            {'id':'cropped-download','before':'notation window omitted raw attacks from downloadable events.json','after':'raw_events exports complete original attacks, events remains notation grid; rescore hash unchanged'},
            {'id':'cached-audio-integrity','before':'cache-only verified cached metadata but did not hash current source audio','after':'hash source on every evaluation before cache reuse; changed-audio regression rejects without model'},
            {'id':'running-server-compatibility','before':'new strategy string rejected by running older ROUND-02 code','after':'persist weak plus optional secondary policy; frontend explicitly requests band; 8000 never stopped'},
            {'id':'routing-coverage','before':'auto E2E only covered band input that old classifier already separated','after':'real drum-only auto E2E observes separating despite diagnostic drums; explicit fast path also tested'}],
        'regressions_before':{'tempo_and_export':'3 failed, 2 passed','cached_audio':'1 failed'},
        'final_commands':commands,
        'protected_snapshot_file_count':len(proof['files']),
        'user_port8000_pid_preserved':int(proof['port8000']),
        'instructions_unchanged_since_first_commit':subprocess.check_output(['git','diff','4292475','--','docs/ai/instructions'],text=True)=='',
        'remaining':['G3/G4/G7/G8/R3 below fixed targets; closedHH and some tom subclasses regress','R5 original classification criterion unproven after removal; separation coverage is a separate metric','Longest-playing-passage heuristic can omit long-rest sections from notation, complete raw_events now available','iOS Safari recording/upload/display and physical printing remain user acceptance','Existing8000 needs user-chosen restart to load new Python code; no restart performed'],
        'no_pr_or_merge':True}
(runtime.ROOT/'docs/verification/round-02-fix-review.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print('Review recorded',len(status),'changed paths, protected',len(proof['files']),'files, userPID',proof['port8000'])
