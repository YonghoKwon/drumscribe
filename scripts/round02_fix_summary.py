"""Final numeric-only evidence; copyrighted inputs and results stay in var/real."""
from pathlib import Path
import json,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from evaluation.cache import cache_directory
from round02_summarize import xml_metrics

def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
    old=read(runtime.ROOT/'docs/verification/round-02-final.json')
    reports={name:read(runtime.ROOT/f'evaluation/results/{name}.json') for name in ('drums_only','band_mix')}
    commands=read(runtime.ROOT/'docs/verification/round-02-fix-commands.json')
    suite=next(r for r in commands if r['name']=='G1-G6')
    output=(runtime.ROOT/suite['log']).read_text(encoding='utf-8',errors='replace')
    match=re.search(r'(\d+) passed in ([\d.]+)s',output)
    assert match and suite['exit_code']==0,output[-3000:]
    parity=[]
    for name in reports:
        manifest=read(runtime.ROOT/f'evaluation/datasets/{name}.json')
        for item in manifest['tracks']:
            actual=read(cache_directory(manifest,name)/(item['id']+'.json'))['events']
            expected=read(runtime.VAR/f'round02-fix/expected/{name}'/(item['id']+'.json'))
            core=lambda es:sorted((e['onset'],e['instrument'],e['model_pitch'],e['velocity']) for e in es)
            parity.append({'id':item['id'],'exact':core(actual)==core(expected)})
    assert all(r['exact'] for r in parity),'Product/candidate mismatch'
    real=read(runtime.VAR/'real/shutdown/fix-final-metrics.json')
    readability=[xml_metrics(runtime.VAR/f'real/shutdown/lv{i}/fix-final/score.musicxml') for i in (1,2)]
    gates={
        'R1':'PASS' if all(abs(r['tempo_error_percent'])<=2 for r in real) else 'FAIL',
        'R2':'PASS' if all(abs(r['measure_count']-r['reference_performance_measures'])<=2 and r['first_downbeat_error_seconds']<=r['sixteenth_seconds'] for r in real) else 'FAIL',
        'R3':'PASS' if all(real[1]['grid_f1'][k]['f1']>=n for k,n in [('kick',.8),('snare',.8),('hat',.65)]) else 'FAIL',
        'R4':'PASS' if all(r['beams']>0 and r['two_voices'] and r['rest_problem_percent']<=5 for r in readability) else 'FAIL',
        'R5':'FAIL'}
    notation=[read(runtime.ROOT/f'evaluation/results/{name}-notation.json') for name in reports]
    browser=read(runtime.ROOT/'docs/verification/round-02-fix-browser.json')
    result={'G1':{'before':old['G1']['passed'],'passed':int(match[1]),'seconds':float(match[2]),'gate':'PASS'},
            'G2':{'http':browser['health_http'],'gate':'PASS' if browser['health_http']==200 else 'FAIL'},
            'G3':{'before':old['G3']['after'],'after':reports['drums_only']},
            'G4':{'before':old['G4']['after'],'after':reports['band_mix']},
            'G5':{'tracks':sum(map(len,notation)),'measures':sum(r['measure_count'] for rows in notation for r in rows),'errors':sum(r['duration_errors'] for rows in notation for r in rows)},
            'G6':read(runtime.VAR/'e2e-proof.json'),'G7':{'before':old['G7']['after'],'after':reports['drums_only']['detail'],'gate':reports['drums_only']['G7']},
            'G8':read(runtime.ROOT/'docs/verification/round-02-fix-g8.json'),
            'real_before':old['real_after'],'real_after':real,'real_gates':gates,'readability':readability,
            'auto':read(runtime.ROOT/'docs/verification/round-02-fix-auto.json'),
            'velocity':read(runtime.ROOT/'docs/verification/round-02-fix-expected.json'),
            'candidate_product_parity':parity,'browser':browser,
            'measurement_note':'G3/G7 retain original known-drum20 direct-input evaluation; default-separation paired20 comparison is reported separately. R5 original classification gate is not replaced by separation coverage.'}
    result['G5']['gate']='PASS' if result['G5']['errors']==0 else 'FAIL'
    (runtime.ROOT/'docs/verification/round-02-fix-final.json').write_text(json.dumps(result,indent=2)+'\n')
    print('G1',result['G1'],'G3',reports['drums_only']['micro']['f1'],'G4',reports['band_mix']['micro']['f1'],'G8',result['G8']['after'],'R',gates,'parity',len(parity),flush=True)
if __name__=='__main__':main()
