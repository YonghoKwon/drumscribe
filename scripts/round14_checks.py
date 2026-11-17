"""Final affected tests + unchanged Node suites; preserve full-suite evidence."""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from scripts.round14_common import OUT,write,sha


def main():
    dest=OUT/'checks';dest.mkdir(parents=True,exist_ok=True)
    env={**os.environ,'CUDA_VISIBLE_DEVICES':'-1','HF_HUB_OFFLINE':'1','PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','DRUMSCRIBE_TRANSCRIBER':'original'}
    report={}
    root=ET.parse(dest/'pytest.xml').getroot()
    report['full_suite']={k:sum(int(s.get(k,0)) for s in root.iter('testsuite')) for k in ('tests','failures','errors','skipped')}
    report['full_suite']['phase']='before final navigation/bracket additions; final affected suites rerun below'
    report['full_suite']['failure_names']=[f'{t.get("classname")}::{t.get("name")}' for t in root.iter('testcase') if t.find('failure') is not None]
    with (dest/'pdf-final.log').open('w',encoding='utf-8') as log:
        run=subprocess.run([sys.executable,'-X','utf8','-m','pytest','-q','tests/test_musescore4.py','tests/test_pdf_scores.py',
            'tests/test_round08_pdf.py','tests/test_outline_pdf.py','-o','cache_dir=var/cache/pytest',
            '--basetemp=var/tmp/round14-final-pdf','--junitxml='+str(dest/'pdf-final.xml')],env=env,stdout=log,stderr=subprocess.STDOUT)
    root=ET.parse(dest/'pdf-final.xml').getroot()
    report['pdf_final']=dict(returncode=run.returncode,**{k:sum(int(s.get(k,0)) for s in root.iter('testsuite')) for k in ('tests','failures','errors','skipped')})
    report['nodes']=[]
    for script in ('tests/live_engine_test.mjs','tests/round08_live_test.mjs','tests/round08_worklet_test.mjs','tests/timing_engine_test.mjs','tests/round10_audio_test.mjs'):
        r=subprocess.run(['node',script],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
        (dest/(script.split('/')[-1]+'.log')).write_text(r.stdout,encoding='utf-8')
        report['nodes'].append(dict(script=script,returncode=r.returncode))
    report['implementation_files']={p:sha(__import__('pathlib').Path(p)) for p in ('backend/app/scores/importer.py','backend/app/scores/musescore4.py','tests/test_musescore4.py')}
    write(dest/'results.json',report);print(report,flush=True)


if __name__=='__main__':main()
