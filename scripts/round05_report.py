"""Aggregate-only Korean ROUND-05 report; no score/audio contents are committed."""
import argparse
from collections import Counter,defaultdict
import statistics
import subprocess
from training.common import ROOT,read,write,digest
from scripts.round05_workflow import OUT,REPORT,LEDGER,TUNING,frozen,status
from scripts.round05_progress import update,verified_text


def fmt(value):
    return 'N/A' if value is None else f'{value:.6f}'


def expressive_probes(ref,raw,velocities):
    """Descriptive tuning-only probes; no product thresholds or rules selected."""
    all_velocity=[e['velocity'] for e in raw['events']]
    grace=[];hairpins=[];seen=set()
    for b in ref['bars']:
        for e in b.get('excluded_hits',[]):
            if e.get('metric_position') is not False:continue
            anchor=ref['first_downbeat_seconds']+((b['number']-1)*4+e['beat'])*60/ref['bpm']
            nearby=sorted(x['onset'] for x in raw['events'] if x['instrument']==e['instrument'] and abs(x['onset']-anchor)<=.25)
            grace.append(dict(instrument=e['instrument'],near_anchor_events=len(nearby),
                minimum_adjacent_interval=min((y-x for x,y in zip(nearby,nearby[1:])),default=None),
                scope='descriptive +/-250ms around following-note anchor; actual grace onset unknown, not accuracy'))
    for mark in ref.get('source_hairpins',[]):
        geometry=(mark['page'],mark['type'],tuple(mark['rect']))
        if geometry in seen:continue
        seen.add(geometry)
        x0,y0,x1,y1=mark['rect'];cy=(y0+y1)/2
        page=[b for b in ref['bars'] if b['page']==mark['page']]
        nearest=min(page,key=lambda b:abs(b['source_rect'][3]-cy))
        row=[b for b in page if abs(b['source_rect'][3]-nearest['source_rect'][3])<.1]
        samples=defaultdict(dict);written=Counter()
        for b in row:
            for e in b['score_events']:
                if not e.get('new_attack',True) or e.get('tick') is None:continue
                if not x0<=e['source_xy'][0]<=x1:continue
                inst=e['instrument'];key=(b['number'],e['tick'],inst);written[inst]+=1
                if key in velocities:samples[inst][key]=velocities[key]
        inst=max(samples,key=lambda i:len(samples[i])) if samples else None
        values=[v for k,v in sorted(samples[inst].items())] if inst else []
        half=len(values)//2
        hairpins.append(dict(type=mark['type'],instrument=inst,matched=len(values),
            written=written.get(inst,0),late_minus_early_median=statistics.median(values[-half:])-statistics.median(values[:half]) if half else None,
            scope='unique graphic span projected to nearest staff row and notehead x; layout-derived span, not independently timed dynamics ground truth'))
    # Open/close instruction continuations can be tested at already frozen cells.
    state=None;support=matched=correct=0
    for b in ref['bars']:
        for d in b.get('directives',[]):
            if d.get('state') in ('open_hat','closed_hat'):state=d['state']
        if state is None:continue
        for e in b['hits']:
            if e['instrument'] not in ('open_hat','closed_hat','pedal_hat'):continue
            support+=1
            found=[inst for bar,tick,inst in velocities if bar==b['number'] and tick==e['tick'] and inst in ('open_hat','closed_hat','pedal_hat')]
            if found:
                matched+=1;correct+=int(e['instrument'] in found)
    return dict(velocity=dict(events=len(all_velocity),minimum=min(all_velocity),median=statistics.median(all_velocity),maximum=max(all_velocity),
            saturated_127=sum(v==127 for v in all_velocity),saturated_fraction=sum(v==127 for v in all_velocity)/len(all_velocity)),
        grace_anchor_probes=grace,hairpin_velocity_probes=hairpins,
        hh_directive_regions=dict(reference=support,grid_family_matches=matched,correct_articulation=correct,conditional_accuracy=correct/matched if matched else None),
        hand_label_present=sum('hand' in e or 'sticking' in e for e in raw['events']),
        ghost_labelled_tuning_samples=ref['notation_inventory']['symbols']['ghost_parenthesized_notes'])


def notation():
    from evaluation.metrics.onsets import counts
    from backend.app.notation.score import quantize
    rows=[];probes=[]
    for song in ('gaehwa','pichailban'):
        for level in (1,2,3):
            frozen(song);ref=read(OUT/song/f'lv{level}.reference.json')
            inventory=ref['notation_inventory']
            rows.append(dict(song=song,level=level,symbols=inventory['symbols'],unsupported=inventory['unsupported_present'],excluded=ref['excluded_hit_counts']))
            if song!='gaehwa':continue
            data=read(OUT/song/f'lv{level}/round05/final/result.json');raw=data['raw']
            grid,_,origin=quantize(raw['events'],raw['duration'],ref['bpm'],ref['first_downbeat_seconds'])
            velocities={}
            for e in grid:
                tick=e['grid_tick']+origin;key=(tick//16+1,tick%16,e['instrument'])
                velocities[key]=max(velocities.get(key,0),e['velocity'])
            positive=[];negative=[];accent_n=0;grace_n=0;roll_ref=[]
            for b in ref['bars']:
                for e in b['score_events']:
                    if not e.get('new_attack',True):continue
                    is_accent='accent' in e.get('articulations',[])
                    accent_n+=int(is_accent)
                    if e.get('tick') is not None and e['instrument']=='snare':
                        key=(b['number'],e['tick'],e['instrument'])
                        if key in velocities:(positive if is_accent else negative).append(velocities[key])
                for e in b.get('excluded_hits',[]):
                    if e.get('metric_position') is False:grace_n+=1
                    elif e.get('tremolo_slashes'):
                        from fractions import Fraction
                        onset=ref['first_downbeat_seconds']+((b['number']-1)*4+float(Fraction(e['beat_fraction'])))*60/ref['bpm']
                        roll_ref.append((onset,e['instrument']))
            auc=(sum((p>n)+.5*(p==n) for p in positive for n in negative)/(len(positive)*len(negative))) if positive and negative else None
            roll={}
            for inst in {e[1] for e in roll_ref}:
                rr=[e[0] for e in roll_ref if e[1]==inst];pp=[e['onset'] for e in raw['events'] if e['instrument']==inst]
                roll[inst]=dict(reference=len(rr),matched_within_50ms=counts(rr,pp).tp if hasattr(counts(rr,pp),'tp') else counts(rr,pp)['tp'])
            probes.append(dict(song=song,level=level,accent_written=accent_n,accent_snare_grid_matches=len(positive),normal_snare_grid_matches=len(negative),
                accent_velocity_median=statistics.median(positive) if positive else None,normal_velocity_median=statistics.median(negative) if negative else None,
                accent_velocity_auc=auc,grace_nonmetric=grace_n,roll_onset_coverage=roll,
                expressive=expressive_probes(ref,raw,velocities),
                scope='selection-song final outputs only; velocity AUC on grid-matched snare notes; no threshold selected, coverage conditional on detection; roll diagnostic keeps raw same-class +/-50ms one-to-one'))
    result=dict(inventory=rows,probes=probes,implemented=False,
        limitations=['Velocity is model-estimated, not calibrated force; accent and ghost markers need independent labels across kits.',
            'Nonmetric grace has no measured onset label, so grace/flam precision/recall is unverified.',
            'No labeled ghost notes in tuning gaehwa; pichailban ghosts remain confirmation-only, no feasibility fitting.',
            'R/L sticking cannot be identified uniquely from event pitch/velocity/spacing.',
            'Hairpin probes project graphics to nearby noteheads; time-aligned marking spans and calibrated relative velocity remain unverified.',
            'M mute/choke meaning remains uncertain; output has no validated choke/hand sensor.'])
    write(REPORT/'round-05-notation-gap.json',result)
    update('D','표기 빈도와 개화 악센트 velocity/롤 onset 가능성 측정 완료. 구현 없음. 최종 게이트·보호·커밋 정리.',evaluated=True)


def cymbal_diagnosis():
    rows=read(REPORT/'round-05-diagnosis.json')
    output=[]
    for row in rows:
        m=row['metrics'];conf=m['errors']['confusion']
        output.append(dict(song=row['song'],level=row['level'],input=row['input'],policy=row['policy'],
            hat=m['grid_f1']['hat'],crash=m['grid_f1']['crash'],open_hat=m['grid_f1']['open_hat'],closed_hat=m['grid_f1']['closed_hat'],pedal_hat=m['grid_f1']['pedal_hat'],
            confusion={k:v for k,v in conf.items() if any(s in k for s in ('hat','crash','ride','china','splash'))},
            grid_shift=m['errors']['one_tick_shift'],missed=m['errors']['missed'],false_positive=m['errors']['false_positive']))
    write(REPORT/'round-05-cymbals.json',output)
    return output


def gate_summary():
    public=read(REPORT/'round-05-public.json');real=read(REPORT/'round-05-real.json')
    tests=read(REPORT/'round-05-tests.json');time=read(REPORT/'round-05-time-health.json')
    gates={
        'G1':dict(status=tests['gate'],numbers=tests['suites']),
        'G2':dict(status=time['gate'],numbers=dict(port=time['port'],health=time['health'])),
        'G3':dict(status=public['drums_only']['gate'],numbers=dict(micro=public['drums_only']['micro']['f1'],classes=public['drums_only']['per_class'],mean=public['drums_only']['track_mean_f1'])),
        'G4':dict(status=public['band_mix']['gate'],numbers=dict(micro=public['band_mix']['micro']['f1'],classes=public['band_mix']['per_class'],mean=public['band_mix']['track_mean_f1'])),
        'G5':dict(status=read(REPORT/'round-05-notation.json')['gate'],numbers=dict(scores=read(REPORT/'round-05-notation.json')['score_count'],errors=read(REPORT/'round-05-notation.json')['total_errors'])),
        'G6':dict(status='PASS' if tests['suites']['final']['failures']==tests['suites']['final']['errors']==0 else 'FAIL',numbers=read(REPORT/'round-05-e2e.json')),
        'G7':dict(status=public['drums_only']['G7'],numbers=public['drums_only']['detail']),
        'G8':dict(status=public['g8']['gate'],numbers=public['g8']['after'])}
    for name in ('R1','R2','R3','R6'):
        details=[]
        for row in real:
            m=row['final'];key=f'{row["song"]}-lv{row["level"]}'
            if name=='R1':details.append(dict(item=key,value=m['tempo_error_percent'],pass_=abs(m['tempo_error_percent'])<=2))
            elif name=='R2':details.append(dict(item=key,measure_delta=m['measure_delta'],first_error=m['first_downbeat_error_seconds'],tolerance=m['sixteenth_seconds'],pass_=abs(m['measure_delta'])<=2 and m['first_downbeat_error_seconds']<=m['sixteenth_seconds']))
            elif name=='R3' and row['role']=='confirmation':
                for inst,minimum in [('kick',.8),('snare',.8),('hat',.65)]:
                    v=m['grid_f1'][inst];details.append(dict(item=key+'.'+inst,value=v['f1'],reference=v['reference'],pass_=v['f1'] is not None and v['f1']>=minimum))
            elif name=='R6' and (row['song']=='cheongrok' and row['level']==2 or row['song']=='pichailban' and row['level'] in (2,3)):
                for inst in ('open_hat','crash','ride','tom'):
                    v=m['grid_f1'][inst];details.append(dict(item=key+'.'+inst,value=v['f1'],reference=v['reference'],excluded=v['reference']<30,pass_=v['reference']<30 or v['f1']>=.5))
                v=m['partitions']['fill']['micro'];details.append(dict(item=key+'.fill',value=v['f1'],reference=v['reference'],pass_=v['f1'] is not None and v['f1']>=.5))
        gates[name]=dict(status='PASS' if all(x['pass_'] for x in details) else 'FAIL',numbers=details)
    gates['F1']=dict(status=read(REPORT/'round-04-leakage.json')['gate'],numbers='ROUND-04 audit inherited; no ROUND-05 training or user material used in training')
    gates['F2']=dict(status=read(REPORT/'round-05-product-parity.json')['gate'],numbers='ROUND-04 full checkpoint replay inherited; fresh final tuning inference exact; confirmation never replayed; training bit-exact resume still FAIL7/7 maxΔ.002026960')
    gates['F3']=dict(status=read(REPORT/'round-05-fallback.json')['gate'],numbers='actual original override and genuinely absent local fine-tune path reproduce original events exactly')
    write(REPORT/'round-05-gates.json',gates);return gates


def report():
    cymbals=cymbal_diagnosis();gates=gate_summary()
    real=read(REPORT/'round-05-real.json');selected=read(ROOT/'training/round05-selection.json');choice=read(REPORT/'round-05-selection.json')
    public=read(REPORT/'round-05-public.json');adoption=read(REPORT/'round-05-adoption.json');timing=read(REPORT/'round-05-time-health.json')
    gap=read(REPORT/'round-05-notation-gap.json');old=read(REPORT/'round-04-public-original.json');ft=read(REPORT/'round-04-public-finetuned.json')
    lines=['즉시 보고: ROUND-05 A→B→C→D 완료. 피차일반은 구성 동결 커밋 후 원본/미세조정/최종 비교 1회만 수행, 확인 후 재선택 없음.',
        '', '# ROUND-05 결과', '',
        f'브랜치 `feat/round-05-real-songs`. 동결 커밋 `{read(LEDGER)["confirmation_commit"]}`. 기본 구성 **{adoption["default"]}**. PR·merge 없음.', '',
        '## 개화 기준선과 실제 곡 확인', '',
        '모든 값은 동결 정답 시계의 정확한 16분 격자, 모든 velocity 포함. 명시된 제외 위치만 양쪽에 대칭 적용했다. 기존 두 곡 8평가의 기존 항목은 변경 전후 완전 일치했다. 새 곡의 첫 박은 영상 커서 기반이며 ±0.05초 및 음향 동기 미검증 한계를 유지한다.', '',
        '|곡·레벨·역할|세부 micro 원본/미세조정/최종|킥 원본/미세조정/최종|스네어 원본/미세조정/최종|햇 묶음 원본/미세조정/최종|',
        '|---|---|---|---|---|']
    def triple(row,get):return ' / '.join(f'{get(row[m]):.6f}' for m in ('original','finetuned','final'))
    for row in real:
        lines.append(f'|{row["song"]} Lv{row["level"]} {row["role"]}|{triple(row,lambda m:m["all_micro"]["f1"])}|'+
            '|'.join(triple(row,lambda m,i=i:m['grid_f1'][i]['f1']) for i in ('kick','snare','hat'))+'|')
    lines+=['','|곡·레벨|최종 BPM오차%|마디차|첫 박 오차초|일반/필인 micro-F1|','|---|---:|---:|---:|---|']
    for row in real:
        m=row['final'];lines.append(f'|{row["song"]} Lv{row["level"]}|{m["tempo_error_percent"]:.6f}|{m["measure_delta"]}|{m["first_downbeat_error_seconds"]:.6f}|{fmt(m["partitions"]["ordinary"]["micro"]["f1"])}/{fmt(m["partitions"]["fill"]["micro"]["f1"])}|')
    lines+=['','기보 구간은 3초 이상 키트 타격이 끊길 때 나눈 최장 연주 구간만 택하는 기존 휴리스틱이다. 새 곡에서 이 구간이 잘려 개화는 134마디 중 48~49마디, 피차일반은 167마디 중 83마디가 됐다. 격자 F1은 이 기보 구간과 별도로 전체 raw를 고정 정답 시계에서 비교한다. 개화 Lv2 킥의 한 칸 밀림 잔여는 원본239/미세조정247건이므로 낮은 격자 F1을 음향 분류만의 문제로 단정할 수 없다. 영상 커서와 오디오 시계의 독립 검수가 필요하며 이번에는 정답·시계·매칭을 바꾸지 않았다.', '',
        '세부 악기별(페달·탐3종 포함), 필인/일반 분할과 오류 수는 [전체 실제 지표](../../verification/round-05-real.json), 개화 기준선은 [A 기준선](../../verification/round-05-baseline.json)에 있다. 사용자 악보·오디오·전곡 이벤트는 var/real 밖에 싣지 않았다. Shut down의 기존 정답은 햇 묶음만 있고 필인 표시가 없어 햇 세부·필인 분할은 N/A(미검증)다. 결과를 본 뒤 라벨을 추가하지 않았다.', '',
        '## 하이햇·크래시 오류와 조정용 선택', '',
        '아래 비교는 조정용 자료만 사용했다. 오분류 연결은 같은 칸 잔여의 진단용 연관이며 음향 인과관계를 확정하지 않는다. 격자 밀림은 ±1칸 진단으로만 세고 F1 정답으로 인정하지 않는다.', '',
        '|조정용 입력|정책|햇 F1/FP/FN|크래시 F1/FP/FN|오픈→클로즈/페달 혼동|전체 1칸 밀림|', '|---|---|---|---|---|---|']
    for r in cymbals:
        if r['policy'] not in ('original-w1h1','finetuned-w0h0','finetuned-w0h1','finetuned-w1h1'):continue
        h,c=r['hat'],r['crash'];conf=r['confusion'];detail='N/A' if r['song']=='shutdown' else str(conf.get('open_hat->closed_hat',0))+'/'+str(conf.get('open_hat->pedal_hat',0))
        lines.append(f'|{r["song"]} Lv{r["level"]} {r["input"]}|{r["policy"]}|{h["f1"]:.4f}/{h["fp"]}/{h["fn"]}|{c["f1"]:.4f}/{c["fp"]}/{c["fn"]}|{detail}|{r["grid_shift"]}|')
    lines+=['','하락 원인은 두 가지로 나뉜다. 조정용 Shut down Lv1/청록 Lv1에서 햇 FN은 원본 141/39→미세조정 단독 181/181로 늘었다. 약한 타격 2차를 켜면 132/135로 줄어 후처리 OFF가 누락을 키웠음을 직접 확인했다. sustain050은 라벨만 바꾸므로 햇 묶음의 누락을 복원하지 못한다. Shut down의 햇→라이드 잔여 혼동은 45→94건으로 늘었다. 크래시는 두 곡 모두 TP17을 유지했지만 FP가 10/1→38/9로 늘어 정밀도가 하락했다. 따라서 크래시 회귀를 분리 손실이나 미검출만으로 설명할 수 없다. 개화는 일부 지표가 반대로 개선되어 모든 실제 곡의 동일한 회귀라고 일반화하지 않는다.', '',
        'ON/OFF 전체 조합과 다른 심벌 혼동도 [오류 원본](../../verification/round-05-diagnosis.json)에 보존했다. 실제 타격의 미검출/오검출은 FP/FN으로 보고, 악기군 내·다른 심벌 혼동은 잔여 혼동표로 분리했다. 악기별 잔여 미검출/오검출/1칸밀림도 residual_by_class에 보존했다. 분리 전후의 오류 변화가 크더라도 단독 stem 열화의 인과 증명은 아니다. 전자드럼 중심 학습 분포와 실제 심벌 음색·잔향의 차이는 원인 가설이며, 추가 학습으로 검증하지 않았다.', '',
        f'고정 구성: `{selected["composition"]}`. 가중치 `{selected["weights_sha256"]}`. 탐 `spectral_adaptive`; w=약한타격2차, h=sustain050. 악기군별 소유권 하나, 같은 악기·같은 onset 중복은 높은 velocity 하나, 다른 악기 동시타격은 보존한다.', '',
        f'선택 기준: {selected["selection_rule"]}. {len(choice["candidates"])}후보, 적격 {sum(v["eligible"] for v in choice["candidates"].values())}, 선택 평균 {selected["objective"]:.6f}. E-GMD 원음/밴드 각각의 미세조정 단독 선택 기준 {selected["egmd_finetuned_baseline"]}. 추가 학습 없음. [전체 후보](../../verification/round-05-selection.json).', '',
        '|후보|적격|실제3곡 평균|E-GMD drums/band|','|---|---|---:|---|']
    top=sorted(choice['candidates'],key=lambda k:-choice['candidates'][k]['objective'])[:5]
    for key in dict.fromkeys([selected['name'],'original-w1h1','finetuned-w0h0',*top]):
        v=choice['candidates'][key];label=key.replace('|','\\|');lines.append(f'|{label}|{v["eligible"]}|{v["objective"]:.6f}|{v["egmd"]["drums_only"]["micro"]["f1"]:.6f}/{v["egmd"]["band_mix"]["micro"]["f1"]:.6f}|')
    lines+=['','## 공개 세트·처리시간·적용', '', '|항목|원본|미세조정 단독|최종|','|---|---:|---:|---:|']
    for name in ('drums_only','band_mix'):
        lines.append(f'|{name} micro|{old[name]["micro"]["f1"]:.6f}|{ft[name]["micro"]["f1"]:.6f}|{public[name]["micro"]["f1"]:.6f}|')
        partition=public[name]['comparison_partitions']
        lines.append(f'|{name} 확인용 micro|{partition["original"]["holdout"]["micro"]["f1"]:.6f}|{partition["finetuned"]["holdout"]["micro"]["f1"]:.6f}|{partition["final"]["holdout"]["micro"]["f1"]:.6f}|')
    lines += ['',f'4분 곡 처리 **{timing["wall_seconds"]:.3f}초** (서버 파이프라인 {timing["pipeline_seconds"]:.3f}초). 새 별도포트 {timing["port"]}, decode→분리→선택한 모델→박자→MusicXML 전체 실측. 피차일반을 속도검사에 재사용하지 않았다. 사용자8000 PID {timing["port8000_pid_after"]} 보존.', '',
        f'적용: **{adoption["default"]}**; 사전 규칙 위반 {len(adoption["violations"])}개. 절대 게이트 통과와 적용규칙을 분리한다. 가중치/선택 파일 부재는 원본+원본 후처리로 복귀한다. `DRUMSCRIBE_TRANSCRIBER=original`로 되돌리고, `real_songs`로 이번 고정 구성을 선택한다. 사용자8000은 재시작하지 않았다.', '',
        '|적용규칙 위반 항목|원본 대비 변화|조건|','|---|---:|---|']
    for v in adoption['violations']:lines.append(f'|{v["item"]}|{v["delta"]:.6f}|{v["rule"]}|')
    lines+=['','## 게이트', '', 'R1 ±2%, R2 마디±2/첫박≤16분1칸, R3 킥·스네어≥.80/햇≥.65, R6 정답≥30인 세부 항목≥.50/필인 micro≥.50. G3/G4/G7/G8의 기존 세트·문턱·원시±50ms 매칭은 그대로다.', '', '|게이트|판정|측정 근거|','|---|---|---|']
    for key,g in gates.items():
        if key in ('G3','G4'):number=f'micro {g["numbers"]["micro"]:.6f}, 평균 {g["numbers"]["mean"]:.6f}'
        elif key in ('G7','G8'):number=', '.join(f'{k}={v["f1"]:.6f}(n{v["reference"]})' for k,v in g['numbers'].items())
        elif key.startswith('R'):number='; '.join(f'{v["item"]}: '+(fmt(v['value']) if 'value' in v else f'마디Δ{v["measure_delta"]}, 첫박{v["first_error"]:.6f}s')+(' 표본<30 판정제외' if v.get('excluded') else ' PASS' if v['pass_'] else ' FAIL') for v in g['numbers'])
        else:number=str(g['numbers']) if key!='G6' else '실제모델 API drums/band/auto/auto_drums 및 raw 불변; final suite 참고'
        lines.append(f'|{key}|{g["status"]}|{number}|')
    lines+=['','G1 전체 기존 기대값은 원본 호환 모드, 최종 구성은 별도 실제 E2E·전체 기보 테스트로 검사했다. F1/F2의 학습·전체 체크포인트 재현 근거는 ROUND-04에서 승계했고 이번에는 추가 학습 없이 최종 조합의 새 조정용 추론 일치를 검증했다. 피차일반 재추론은 하지 않았다. 학습 중단복원 비트일치 7/7 FAIL(maxΔ .002026960)은 해결되지 않았다. [게이트 상세](../../verification/round-05-gates.json).', '',
        '## 표기 차이와 추정 가능성(구현 없음)', '', '|곡·레벨|꾸밈음|트레몰로 원음표|악센트|고스트|헤어핀|R/L|', '|---|---:|---|---:|---:|---:|---|']
    for r in gap['inventory']:
        s=r['symbols'];lines.append(f'|{r["song"]} Lv{r["level"]}|{s["nonmetric_grace_notes"]}|{s["tremolo_noteheads_by_slashes"]}|{s["accents"]}|{s["ghost_parenthesized_notes"]}|{s["hairpins"]}|{s["stick_R"]}/{s["stick_L"]}|')
    lines+=['','라이드벨은 매핑 미지원이나 새 악보에 명시되지 않았다. 꾸밈음·플램, 롤·32분, 악센트, 괄호 고스트, 헤어핀, 손순서, 하이햇 지속 문구, 피차일반 M(뮤트/초크 추정·미확정)이 남는다. 개화만으로 얻은 가능성 수치는 다음과 같다.', '',
        '|개화 레벨|악센트 일치/기보|악센트/일반 스네어 velocity 중앙값|velocity AUC|롤 onset coverage ±50ms|', '|---|---|---|---|---|']
    for r in gap['probes']:lines.append(f'|{r["level"]}|{r["accent_snare_grid_matches"]}/{r["accent_written"]}|{fmt(r["accent_velocity_median"])}/{fmt(r["normal_velocity_median"])}|{fmt(r["accent_velocity_auc"])}|{r["roll_onset_coverage"] or "N/A"}|')
    lines+=['','악센트 velocity AUC 0.508547은 강한 분리력을 보이지 않았다. 아래는 세기·간격 기반 추가 가능성 측정이며 문턱값을 선택하거나 제품 규칙을 만들지 않았다.', '',
        '|개화 레벨|velocity 127 포화|H.H 지속지시 구간 격자 매치/정답|매치 중 세부상태 일치|헤어핀 전후 세기 중앙값 차이|',
        '|---|---|---|---|---|']
    for r in gap['probes']:
        e=r['expressive'];v=e['velocity'];hh=e['hh_directive_regions'];slopes=[x['late_minus_early_median'] for x in e['hairpin_velocity_probes'] if x['late_minus_early_median'] is not None]
        lines.append(f'|{r["level"]}|{v["saturated_127"]}/{v["events"]} ({100*v["saturated_fraction"]:.2f}%)|{hh["grid_family_matches"]}/{hh["reference"]}|{hh["correct_articulation"]}/{hh["grid_family_matches"]}|{slopes}|')
    lines+=['','헤어핀은 원본 그래픽을 가장 가까운 보표·음표머리 x좌표로 투영한 보조 구간이다. 독립적으로 시간 정렬한 셈여림 정답은 아니며, 중복 그래픽은 이 가능성 조사에서만 합쳐 원본 빈도와 구분했다. 3곳의 측정 가능한 구간은 세기 차이가 모두 0이었다. H.H 세부상태 일치율은 검출된 타격에 조건부이므로 극히 낮은 격자 검출 범위를 가려서는 안 된다. 꾸밈음 앵커 ±250ms의 같은 악기 출력 수는 Lv2 1/2개, Lv3 0/0개였고 Lv2 한 곳의 최소 간격은 30ms다. 실제 꾸밈음 onset이 없어 이 수를 TP나 재현율로 취급하지 않는다.', '',
        'velocity는 힘의 보정값이 아니며 검출된 스네어에 조건부인 통계다. 조정용 고스트 표본은 0이며 손순서 필드는 모든 출력에 없었다. 고스트·꾸밈음·손순서/M의 추정 정확도는 미검증이고 손순서/M은 현재 event 출력만으로 고유하게 판별할 수 없다. 롤 onset 21/24는 ±50ms 원시시각 대응 수일 뿐 롤 분류 정확도나 32분 기보 구현 검증이 아니다. 이 한계와 정답 재판독·심벌 범례·영상 동기 불확실성은 그대로 남는다.', '',
        '## 보호·재현·사용자 결정', '',
        '- 지시문·freeze·정답 불변, 사용자자료/데이터셋/가중치/체크포인트 미커밋, 추가 학습 없음. 시스템 설정 변경 없음. GPU는 직렬, 사용자8000 유지. 결과 수치 뒤 후보 재선택 없음.',
        '- ROUND-04 한글 진행표는 실제 ASCII 물음표 저장 상태에서 결과 문서로 복원했다. 과거 입력 인코딩 손실은 추정이며 정확한 호출 원인은 미확정. 이번 작성기는 UTF-8 소스/쓰기 및 재독출·대체문자 검사를 수행한다.',
        '- 재현 명령: `python -m scripts.round05_workflow a`, 이어서 `b`는 조정 단계 전용. 확인은 동결커밋 후 `python -m scripts.round05_confirmation real/public`로 수행했으며 ledger가 완료된 피차일반의 중복 평가를 차단한다. 이미 확인 완료한 이 작업에서 real 명령을 다시 실행하지 않는다.',
        '- 사용자 결정: 실패 게이트 상태의 초안 수용 여부, 다음 회차 표기/음색·훈련재현 개선 우선순위, NC/SA를 포함한 가중치 배포 권리 검토, 사용자8000 재시작 시점과 iPhone/iPad/인쇄 직접 수용검사.', '', '## 푸시 커밋', '', '```text']
    lines+=subprocess.check_output(['git','log','--reverse','--format=%h %s','feat/round-04-finetune..HEAD'],text=True,encoding='utf-8').splitlines()
    lines+=['```','최종 보고·보호 증거 커밋은 이 파일과 함께 추가 푸시한다.','']
    # Keep prose Korean; machine/source identifiers remain their exact spelling.
    text='\n'.join(lines)
    verified_text(ROOT/'docs/ai/results/ROUND-05.md',text)
    status_note='A/B/C/D 완료. 피차일반 확인 1회 완료·재추론/재선택 금지. 결과·게이트·보호검증 커밋/푸시 마감.'
    update('D',status_note,immediate=f'완료. 기본 {adoption["default"]}; '+', '.join(k+' '+v['status'] for k,v in gates.items()),evaluated=True,complete=True)
    status(stage='complete',notation_complete=True,final_report_complete=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',choices=('notation','report'));a=p.parse_args();globals()[a.stage]()
