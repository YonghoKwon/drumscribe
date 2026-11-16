"""Serial product checks; confirmation audio is never inferred here."""
import argparse
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from training.common import ROOT,read,write,assert_idle
from scripts.round05_progress import update
from scripts.round05_workflow import OUT,REPORT,LEDGER,barrier,compose,real_banks,stem_for


def parity():
    from backend.app.pipeline import transcribe,checkpoints
    from backend.app.pipeline.ensemble import compose as product_compose
    from evaluation.cache import cache_directory
    selected=read(ROOT/'training/round05-selection.json');cfg=selected['composition']
    data=real_banks('gaehwa',1)
    expected=compose(data['variants'],cfg)
    if expected!=product_compose(data['variants'],cfg):raise RuntimeError('Selection/product merge mismatch')
    os.environ['DRUMSCRIBE_TRANSCRIBER']='real_songs'
    assert_idle();actual=transcribe.transcribe(stem_for('gaehwa',1))
    matched=actual['events']==expected
    write(REPORT/'round-05-product-parity.json',dict(gate='PASS' if matched else 'FAIL',events_exact=matched,events=len(expected),
        scope='fresh final product inference vs independently built selection bank on tuning gaehwa Lv1; no confirmation reused'))
    if not matched:raise RuntimeError('Frozen product differs from selected composition; fix before confirmation')
    os.environ['DRUMSCRIBE_TRANSCRIBER']='original'
    manifest=read(ROOT/'evaluation/datasets/drums_only.json');item=manifest['tracks'][0]
    baseline=read(cache_directory(manifest,'drums_only')/(item['id']+'.json'))
    assert_idle();original=transcribe.transcribe(ROOT/item['audio'])
    resolve=checkpoints.resolve
    def missing(config=None,*,mode=None):
        config=dict(config or read(ROOT/'docs/runtime-config.json'))
        config['finetune_checkpoint']='var/models/finetune/absent-round05-check'
        assert not (ROOT/config['finetune_checkpoint']).exists()
        return resolve(config,mode=mode)
    os.environ['DRUMSCRIBE_TRANSCRIBER']='real_songs';checkpoints.resolve=missing
    try:
        assert_idle();fallback=transcribe.transcribe(ROOT/item['audio'])
    finally:checkpoints.resolve=resolve
    exact=baseline['events']==original['events']==fallback['events']
    write(REPORT/'round-05-fallback.json',dict(gate='PASS' if exact else 'FAIL',events_exact=exact,
        original_signature=original['inference'],missing_signature=fallback['inference'],real_model_inference=True,
        absent_checkpoint=True,installed_weights_changed=False))
    if not exact:raise RuntimeError('F3 fallback differs from original')


def product():
    barrier();folder=ROOT/'var/logs/round05';folder.mkdir(parents=True,exist_ok=True)
    ledger=[]
    # Preserve existing test expectations. The full suite tests the original
    # compatibility mode, and the complete real E2E/notation suite tests final.
    tasks=[('render-drums',['scripts/render_evaluation.py','drums_only'],'real_songs'),
           ('render-band',['scripts/render_evaluation.py','band_mix'],'real_songs'),
           ('full-tests',['-m','pytest','-q','--basetemp=var/tmp/round05-full','--junitxml=var/logs/round05/full.xml'],'original'),
           ('final-e2e-notation',['-m','pytest','-q','tests/test_e2e.py','tests/test_notation.py','--basetemp=var/tmp/round05-final','--junitxml=var/logs/round05/final.xml'],'real_songs')]
    for name,args,mode in tasks:
        assert_idle();update('C',f'제품 게이트 검증 {name}, mode={mode}; 확인용 재추론 없음.',evaluated=True)
        start=time.perf_counter()
        with (folder/(name+'.log')).open('wb') as log:
            done=subprocess.run([sys.executable,*args],stdout=log,stderr=subprocess.STDOUT,
                env={**os.environ,'PYTHONUTF8':'1','DRUMSCRIBE_TRANSCRIBER':mode})
        ledger.append(dict(name=name,exit_code=done.returncode,seconds=time.perf_counter()-start,mode=mode))
        write(REPORT/'round-05-checks.json',ledger)
        print(name,done.returncode,flush=True)
    notation=[]
    from backend.app.notation.score import measure_errors
    from evaluation.cache import cache_directory
    os.environ['DRUMSCRIBE_TRANSCRIBER']='real_songs'
    for name in ('drums_only','band_mix'):
        manifest=read(ROOT/f'evaluation/datasets/{name}.json')
        for item in manifest['tracks']:
            path=cache_directory(manifest,name)/(item['id']+'.musicxml')
            notation.append(dict(set=name,id=item['id'],errors=measure_errors(path)))
    for row in read(REPORT/'round-05-real.json'):
        path=OUT/row['song']/f'lv{row["level"]}/round05/final/score.musicxml'
        notation.append(dict(song=row['song'],level=row['level'],errors=measure_errors(path)))
    write(REPORT/'round-05-notation.json',dict(gate='PASS' if all(not r['errors'] for r in notation) else 'FAIL',score_count=len(notation),scores=notation,total_errors=sum(len(r['errors']) for r in notation)))
    suites={}
    for key in ('full','final'):
        xml=ET.parse(folder/(key+'.xml')).getroot()
        suites[key]={n:sum(int(s.get(n,0)) for s in xml.iter('testsuite')) for n in ('tests','failures','errors','skipped')}
    write(REPORT/'round-05-tests.json',dict(gate='PASS' if all(not c['exit_code'] for c in ledger) else 'FAIL',suites=suites,
        full_suite_mode='original compatibility',final_suite_mode='real_songs actual E2E and notation',expectations_changed=False))
    write(REPORT/'round-05-e2e.json',read(ROOT/'var/e2e-proof.json'))
    update('D','C 검증 완료. D 표기별 빈도·조정용 출력의 추정 가능성 조사 후 최종 문서·푸시.',evaluated=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('parity','product'));a=p.parse_args();globals()[a.stage]()
