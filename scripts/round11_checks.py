"""Run unchanged existing tests on CPU; record missing local assets as failures."""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from scripts.round11_probe import OUT,write

def main():
    dest=OUT/'checks';dest.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'CUDA_VISIBLE_DEVICES':'-1','HF_HUB_OFFLINE':'1','PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original'}
    with (dest/'pytest.log').open('w',encoding='utf-8') as log:
        run=subprocess.run([sys.executable,'-X','utf8','-m','pytest','-q','-o','cache_dir=var/cache/pytest','--basetemp=var/tmp/round11-full-tests','--junitxml='+str(dest/'pytest.xml')],env=env,stdout=log,stderr=subprocess.STDOUT)
    root=ET.parse(dest/'pytest.xml').getroot()
    report=dict(pytest_returncode=run.returncode,**{k:sum(int(s.get(k,0)) for s in root.iter('testsuite')) for k in ('tests','failures','errors','skipped')})
    report['nodes']=[]
    for script in ('tests/live_engine_test.mjs','tests/round08_live_test.mjs','tests/round08_worklet_test.mjs','tests/timing_engine_test.mjs'):
        r=subprocess.run(['node',script],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
        (dest/(script.split('/')[-1]+'.log')).write_text(r.stdout,encoding='utf-8')
        report['nodes'].append(dict(script=script,returncode=r.returncode))
    write(dest/'results.json',report);print(report,flush=True)

if __name__=='__main__':main()
