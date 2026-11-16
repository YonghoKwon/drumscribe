"""Aggregate numeric evidence only; never publish copyrighted score material."""
import hashlib,json,re,subprocess,sys,xml.etree.ElementTree as ET
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from backend.app.notation.score import measure_errors
from backend.app.notation.instruments import group
from backend.app.pipeline.transcribe import inference_signature
from evaluation.cache import cache_directory
from evaluation.metrics.onsets import counts,scores,total
from evaluation.velocity import recall_bands
from round02_candidates import baseline_directory,half

ROOT=runtime.ROOT
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def old_report(name):return json.loads(subprocess.check_output(['git','show',f'2e22b6b:evaluation/results/{name}.json']))
def xml_metrics(path):
    root=ET.parse(path).getroot()
    bad=0
    measures=root.findall('.//measure')
    for m in measures:
        voices={n.findtext('voice') for n in m.findall('note')}
        for voice in voices:
            streak=0
            for n in m.findall('note'):
                if n.findtext('voice')!=voice or n.find('chord') is not None:continue
                streak=streak+1 if n.find('rest') is not None and n.findtext('type')=='16th' else 0
                if streak>=3:bad+=1;break
            else:continue
            break
    return {'measures':len(measures),'beams':len(root.findall('.//beam')),
            'two_voices':all({n.findtext('voice') for n in m.findall('note')}=={'1','2'} for m in measures),
            'consecutive_three_sixteenth_rest_measures':bad,'rest_problem_percent':100*bad/max(1,len(measures)),
            'duration_errors':len(measure_errors(path))}

def main():
    reports={name:load(ROOT/f'evaluation/results/{name}.json') for name in ('drums_only','band_mix')}
    before={name:old_report(name) for name in reports}
    commands=load(ROOT/'docs/verification/round-02-commands.json')
    suite=next(x for x in commands if x['name']=='G1-G6')
    output=(ROOT/suite['log']).read_text(encoding='utf-8',errors='replace')
    passed=re.search(r'(\d+) passed in ([\d.]+)s',output)
    assert passed and suite['exit_code']==0,output[-2000:]
    real_before=load(runtime.VAR/'real/shutdown/baseline-metrics.json')
    real_after=load(runtime.VAR/'real/shutdown/final-metrics.json')
    real_band=load(runtime.VAR/'real/shutdown/band-fallback-metrics.json')
    readability=[]
    for level in (1,2):
        base=runtime.VAR/f'real/shutdown/lv{level}'
        readability.append({'level':level,'before':xml_metrics(base/'baseline/score.musicxml'),'after':xml_metrics(base/'final/score.musicxml'),
                            'manual_band':xml_metrics(base/'band-fallback/score.musicxml')})
    auto=load(ROOT/'docs/verification/round-02-auto.json')
    browser=load(ROOT/'docs/verification/round-02-browser.json')
    velocity={}
    splits={side:{'before':[],'after':[]} for side in ('selection','holdout')}
    parity=[]
    for name in reports:
        manifest=load(ROOT/f'evaluation/datasets/{name}.json')
        bins={key:Counter() for key in ('before','after')}
        for item in manifest['tracks']:
            reference=load(ROOT/item['reference'])
            old=load(baseline_directory(manifest)/(item['id']+'.json'))
            new=load(cache_directory(manifest,name)/(item['id']+'.json'))
            for key,pred in (('before',old),('after',new)):
                for band,value in recall_bands(reference,pred['events']).items():
                    bins[key][band+'_tp']+=value['tp'];bins[key][band+'_reference']+=value['reference']
                cs=[counts([e['onset'] for e in reference if group(e['instrument'])==label],[e['onset'] for e in pred['events'] if group(e['instrument'])==label]) for label in ('kick','snare','hat')]
                splits[half(item)][key].append(total(cs))
            candidate=runtime.VAR/f'round02/candidates/{name}'/(item['id']+'.json')
            if candidate.exists():
                selected=load(candidate)['events']['weak']
                core=lambda events:sorted((e['onset'],e['instrument'],e['velocity']) for e in events)
                parity.append({'id':item['id'],'exact_events':core(selected)==core(new['events'])})
        velocity[name]={key:{band:{'tp':value[band+'_tp'],'reference':value[band+'_reference'],'recall':value[band+'_tp']/value[band+'_reference']} for band in ('0~31','32~63','64~95','96~127')} for key,value in bins.items()}
    splits={side:{key:scores(total(values)) for key,values in pair.items()} for side,pair in splits.items()}
    assert all(p['exact_events'] for p in parity), 'Selected candidate and production inference disagree'
    g5=[load(ROOT/f'evaluation/results/{name}-notation.json') for name in reports]
    real_gate={
        'R1':'PASS' if all(abs(r['tempo_error_percent'])<=2 for r in real_after) else 'FAIL',
        'R2':'PASS' if all(abs(r['measure_count']-r['reference_performance_measures'])<=2 and r['first_downbeat_error_seconds']<=r['sixteenth_seconds'] for r in real_after) else 'FAIL',
        'R3':'PASS' if all(real_after[1]['grid_f1'][key]['f1']>=target for key,target in [('kick',.8),('snare',.8),('hat',.65)]) else 'FAIL',
        'R4':'PASS' if all(r['after']['beams']>0 and r['after']['two_voices'] and r['after']['rest_problem_percent']<=5 for r in readability) else 'FAIL',
        'R5':auto['gate']}
    data={'inference':inference_signature(),'G1':{'gate':'PASS','passed':int(passed[1]),'seconds':float(passed[2])},
          'four_bar_layout':load(ROOT/'docs/verification/round-02-four-bar-layout.json'),
          'optional_adtof_probe':load(ROOT/'docs/verification/round-02-adtof-probe.json'),
          'G2':{'gate':'PASS' if browser['health_http']==200 else 'FAIL','http':browser['health_http']},
          'G3':{'before':before['drums_only'],'after':reports['drums_only']},
          'G4':{'before':before['band_mix'],'after':reports['band_mix']},
          'G5':{'gate':'PASS' if all(r['duration_errors']==0 for records in g5 for r in records) else 'FAIL','tracks':sum(map(len,g5)),'measures':sum(r['measure_count'] for records in g5 for r in records),'errors':sum(r['duration_errors'] for records in g5 for r in records)},
          'G6':load(runtime.VAR/'e2e-proof.json'),'G7':{'before':before['drums_only']['detail'],'after':reports['drums_only']['detail'],'gate':reports['drums_only']['G7']},
          'real_before':real_before,'real_after':real_after,'real_band_fallback':real_band,'real_gates':real_gate,'readability':readability,
          'auto':auto,'velocity':velocity,'splits':splits,'candidate_production_parity':parity,
          'non_regression':{name:reports[name]['micro']['f1']>=before[name]['micro']['f1'] for name in reports}}
    assert all(data['non_regression'].values()),'Validation rejected strategy: frozen-set regression; do not tune on holdout'
    (ROOT/'docs/verification/round-02-final.json').write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps({'G1':data['G1'],'G3':reports['drums_only']['micro'],'G4':reports['band_mix']['micro'],'G7':data['G7'],'R':real_gate,'velocity':velocity,'splits':splits},indent=2))

if __name__=='__main__':main()
