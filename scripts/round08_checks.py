"""Run existing gates without changing expectations or overlapping GPU work."""
import os
import subprocess
import time
import xml.etree.ElementTree as ET
from scripts.round08_common import *
from scripts.round08_browser import active_gpu_jobs
from scripts.round08_protect import check

def main():
    if active_gpu_jobs():raise RuntimeError('User GPU queue is active; do not run tests concurrently')
    dest=OUT/'checks';dest.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter()
    with (dest/'pytest.log').open('w',encoding='utf-8') as log:
        result=subprocess.run([sys.executable,'-X','utf8','-m','pytest','-q','-o','cache_dir=var/cache/pytest',
                               '--junitxml='+str(dest/'pytest.xml')],stdout=log,stderr=subprocess.STDOUT,
                              env={**os.environ,'HF_HUB_OFFLINE':'1','DRUMSCRIBE_TRANSCRIBER':'original','PYTHONUTF8':'1'})
    root=ET.parse(dest/'pytest.xml').getroot();suites=list(root.iter('testsuite'))
    totals={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
    tests=dict(returncode=result.returncode,**totals,seconds=time.perf_counter()-started)
    write(dest/'tests.json',tests);print('tests',tests,flush=True)
    from scripts import round07_public_scores as public
    public.write=lambda path,value:write(dest/'public-notation.json',value)
    public.main()
    e2e=[t for t in root.iter('testcase') if t.get('name','').startswith('test_real_upload_to_musicxml_and_rescore_without_retranscription')]
    report=dict(G1=result.returncode==0,G5=all(r['errors']==0 for r in read(dest/'public-notation.json')),
                G6=len(e2e)==4 and all(t.find('failure') is None and t.find('error') is None and t.find('skipped') is None for t in e2e),tests=tests,protection=check(),G6_evidence='existing tests/test_e2e.py actual model upload→MusicXML; inspect junit per test')
    write(OUT/'checks.json',report);print(report,flush=True)

if __name__=='__main__':main()
