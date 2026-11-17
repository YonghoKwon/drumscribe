"""Read-only protection/freeze audit, never open sealed references."""
from datetime import datetime,timezone
from pathlib import Path
import socket
import subprocess
from scripts.round14_common import OUT,FILES,SOURCE,write,sha,load


def main():
    f=load(OUT/'freeze.json')
    report=dict(at=datetime.now(timezone.utc).isoformat(),implementation_commit=f['implementation_commit'],
        implementation_unchanged=all(sha(Path(p))==h for p,h in f['implementation_files'].items()),
        predictions_unchanged=all(sha(OUT/'final'/f'{k}.score.json')==f['predictions'][k] for k in FILES),
        user_sources_unchanged=all(sha(SOURCE/n)==f['source_sha256'][k] for k,n in FILES.items()),
        instruction_unchanged=subprocess.check_output(['git','hash-object','docs/ai/instructions/ROUND-14.md'],text=True).strip()=='03eb0ade2e5afb6577118b3b7da1a992faf7b41f',
        tracked_var=subprocess.check_output(['git','ls-files','var'],text=True).splitlines(),ports_closed={},korean_utf8={})
    for port in (8850,8851):
        with socket.socket() as s:report['ports_closed'][str(port)]=s.connect_ex(('127.0.0.1',port))!=0
    for p in ('docs/ai/progress/ROUND-14.md','docs/ai/results/ROUND-14.md'):
        if Path(p).exists():
            raw=Path(p).read_bytes();text=raw.decode('utf-8')
            report['korean_utf8'][p]=any('\uac00'<=c<='\ud7a3' for c in text) and '\ufffd' not in text and '??' not in text
    write(OUT/'audit.json',report);print(report,flush=True)
    assert report['implementation_unchanged'] and report['predictions_unchanged'] and report['user_sources_unchanged'] and report['instruction_unchanged']
    assert not report['tracked_var'] and all(report['ports_closed'].values()) and all(report['korean_utf8'].values())


if __name__=='__main__':main()
