"""Verify the initial protection anchors without modifying protected files."""
import json,subprocess,sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import ROOT,read,write,digest

snapshot=read(ROOT/'var/real/cheongrok/protection.json')
changed=[path for path,value in {**snapshot['tracked'],**snapshot['references']}.items() if digest(ROOT/path)!=value]
sources=read(ROOT/'var/real/cheongrok/sources.json')
source_changes=[s['path'] for s in sources if digest(s['path'])!=s['sha256']]
# ROUND-02 explicitly authorized these five files; do not enumerate their folders.
base=Path('C:/Users/ho270/OneDrive/바탕 화면')
old_sources=read(ROOT/'var/real/shutdown/sources.json')
for item in old_sources:
    path=base/('드럼 악보/악보_열드럼' if item['kind']=='pdf' else '드럼 영상/합주용 영상')/item['name']
    if digest(path)!=item['sha256']:source_changes.append(str(path))
main=subprocess.check_output(['git','rev-parse','main'],text=True).strip()
diff=subprocess.check_output(['git','diff','64c90fc','--','docs/ai/instructions/'],text=True)
import httpx
health=httpx.get('http://127.0.0.1:8000/health',trust_env=False).status_code
pid=int(subprocess.check_output(['powershell','-NoProfile','-Command','(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip())
started=datetime.fromisoformat(subprocess.check_output(['git','show','-s','--format=%cI','64c90fc'],text=True).strip())
user_states=[read(path) for path in (ROOT/'var/jobs').glob('*/state.json')]
report=dict(protected_files=len(snapshot['tracked']),references=len(snapshot['references']),
            changed=changed,source_files_checked=len(sources)+len(old_sources),source_changes=source_changes,
            main=main,instructions_diff_empty=not diff,frontend_diff_empty=not subprocess.check_output(['git','diff','2fe58a5','--','frontend/']),
            port8000_before=snapshot['port8000_pid'],port8000_after=pid,port8000_health=health,
            user_jobs_created_during_round=sum(datetime.fromisoformat(s['created_at'])>=started for s in user_states),
            user_jobs_active=sum(s['status'] in ('uploading','queued','running') for s in user_states),
            tracked_var=subprocess.check_output(['git','ls-files','var/'],text=True).splitlines())
report['PASS']=not changed and not source_changes and not diff and main.startswith('2fe58a5') and pid==snapshot['port8000_pid'] and health==200 and not report['tracked_var']
write(ROOT/'docs/verification/round-03-protections.json',report)
print(json.dumps(report,indent=2))
if not report['PASS']:raise SystemExit(1)
