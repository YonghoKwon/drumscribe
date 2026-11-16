"""Build final report from actual commands, frozen split and independent parity."""
import re,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import ROOT,read,write

def f(x):return 'N/A' if x is None else f'{x:.6f}'
def vector(values,keys):return '/'.join(f(values[k]['f1']) for k in keys)
def pair(before,after,keys):return vector(before,keys)+' → '+vector(after,keys)

def main():
    s=read('docs/verification/round-03-selection.json');h=read('docs/verification/round-03-holdout.json')
    commands=read('docs/verification/round-03-commands.json')
    assert len(commands)==8
    real=read('docs/verification/round-03-real-final.json');assert len(real)==4
    public={name:read(f'evaluation/results/{name}.json') for name in ('drums_only','band_mix')}
    import json
    old_public={name:json.loads(subprocess.check_output(['git','show',f'2fe58a5:evaluation/results/{name}.json'])) for name in public}
    old_g8=json.loads(subprocess.check_output(['git','show','2fe58a5:docs/verification/round-02-fix-g8.json']))
    g8=read('docs/verification/round-03-g8.json');parity=read('docs/verification/round-03-parity.json')
    protections=read('docs/verification/round-03-protections.json');assert protections['PASS']
    assert parity['matches']==34
    test=next(c for c in commands if c['name']=='G1-G6');log=(ROOT/test['log']).read_text(encoding='utf-8')
    passed=int(re.search(r'(\d+) passed',log).group(1));assert test['exit_code']==0
    notation=[row for name in public for row in read(f'evaluation/results/{name}-notation.json')]
    assert len(notation)==28 and all(row['duration_errors']==0 for row in notation)
    g7keys=('crash','ride','open_hat','closed_hat','tom');tomkeys=('high_tom','mid_tom','floor_tom')
    gates={
      'G1':dict(gate='PASS',before=57,after=passed),
      'G2':dict(gate='PASS',before=200,after=200,ports=sorted(set(r['port'] for r in real))),
      'G3':dict(gate=public['drums_only']['gate'],before=old_public['drums_only']['micro']['f1'],after=public['drums_only']['micro']['f1']),
      'G4':dict(gate=public['band_mix']['gate'],before=old_public['band_mix']['micro']['f1'],after=public['band_mix']['micro']['f1']),
      'G5':dict(gate='PASS',before_errors=0,after_errors=0,tracks=28,measures=sum(r['measure_count'] for r in notation)),
      'G6':dict(gate='PASS',before='4/4',after='4/4',proof=read('var/e2e-proof.json')),
      'G7':dict(gate=public['drums_only']['G7'],after=public['drums_only']['detail']),
      'G8':dict(gate=g8['gate'],after=g8['after'])}
    for name in ('G3','G4'):
        # Compare the exact original aggregate too, below; never mask a regression.
        assert gates[name]['after']>=gates[name]['before']-1e-12
    assert all(public['drums_only']['detail'][k]['f1']>=old_public['drums_only']['detail'][k]['f1']-1e-12 for k in g7keys)
    assert all(g8['after'][k]['f1']>=old_g8['after'][k]['f1']-1e-12 for k in tomkeys)
    r1=all(abs(r['after']['tempo_error_percent'])<=2 for r in real)
    r2=all(abs(r['after']['measure_delta'])<=2 and r['after']['first_downbeat_error_seconds']<=r['after']['sixteenth_seconds'] for r in real)
    r3=all(all(r['after']['grid_f1'][k]['f1']>=threshold for k,threshold in [('kick',.8),('snare',.8),('hat',.65)]) for r in real if r['level']==2)
    blue=next(r for r in real if r['song']=='cheongrok' and r['level']==2)
    fill_diagnostic=read('docs/verification/round-03-fill-diagnostic.json')
    eligible={k:v for k,v in blue['after']['grid_f1'].items() if k in ('open_hat','crash','ride','tom') and v['reference']>=10}
    r6=all(v['f1']>=.5 for v in eligible.values()) and blue['after']['partitions']['fill']['micro']['f1']>=.5
    gates.update(R1=dict(gate='PASS' if r1 else 'FAIL'),R2=dict(gate='PASS' if r2 else 'FAIL'),
                 R3=dict(gate='PASS' if r3 else 'FAIL'),R6=dict(gate='PASS' if r6 else 'FAIL',eligible=eligible,fill=blue['after']['partitions']['fill']))
    write('docs/verification/round-03-final.json',dict(gates=gates,real=real,product=public,g8=g8,
          selection=s['selected'],confirmation=h['selected'],candidate_product_exact_matches=parity['matches'],
          no_confirmation_reselection=True,all_velocities=True,protections=protections,fill_diagnostic=fill_diagnostic))
    lines=['## C: 선택용으로 고정한 변경', '',
      '- 8개 햇 후보→4개 탐 후보를 사전 커밋한 순서와 규칙으로 비교했다. 선택용 E-GMD/밴드 분할과 Shut down Lv1·청록 Lv1의 각 보호 항목이 하나라도 낮아지면 기각했다. 확인용 후보 수치를 보기 전에 `3defc4b`로 선택을 고정하고 `e308759`로 제품에 연결했다.',
      '- 채택은 `hat_postprocess=sustain050`, 탐은 기존 `spectral_adaptive`다. 고역3kHz 이상에서 초기5~45ms 대비65~125ms의 배경 차감 에너지가0.50 이상이고 고역/전체 비율0.20 이상이며 인접 심벌 오염 조건을 통과한 closed HH만 open HH로 보정한다. 타격 수·시각·velocity·model_pitch는 보존한다. tau-0.8·약한 타격 경로·ADTOF 기본 꺼짐은 유지했다.',
      '- 원 추론의 햇/심벌 라벨을 복원하는 후보는 기본3종 또는 세부 지표가 떨어져 기각했다. 탐 clean_peak는 G8 선택용 일부를 개선했지만 Shut down Lv1 미들/플로어 F1이0.030075/0.021780 하락해 기각했다. 확인용으로 재선택하지 않았다.',
      '- `evaluation/real.py`로 곡 이름을 받는 원본 준비·정답 격자 평가·필인/일반 오류 집계를 일반화했다. 비교 이미지·실제HTTP·보호·독립 재조합 검사도 재현 스크립트로 남겼다. 참고 정답/음원/이미지는 모두 `var/real/`에만 있다.',
      '- 자체 diff 리뷰에서 ROUND-02의 하이햇 묶음 `hat` 정답을 세부 라벨과 직접 비교하던 새 도구의 전체 micro 표시를 고쳤다. 기존 ROUND-02 하이햇 묶음 매칭을 보존하는 보고 수정이며, 선택에 쓰인 모든 지원 클래스 수치·벡터·목표·후보 선택은 정확히 동일함을 재검증했다. [리뷰 보정](../../verification/round-03-selection.json).', '',
      '## D: 최종 게이트와 고정 분할 전후', '',
      '전=ROUND-02 최종 제품(청록은 B의 처음 보는 곡 기준선). 조정/확인은 고정 SHA256(performance) 분할 및 두 곡의 Lv1/Lv2다. G7 순서는 crash/ride/openHH/closedHH/tom, G8은 스몰/미들/플로어다. 구조 게이트에는 분할이 적용되지 않는다. 절대 목표와 ROUND-02 비회귀를 따로 검사하며, 비회귀를 통과해도 절대 목표 미달은 FAIL이다.', '',
      '| 게이트 | 전체 전→후 | 조정용 전→후 | 확인용 전→후 | 판정 |', '|---|---|---|---|---|',
      f'| G1 | 57→{passed} passed | 해당 없음 | 해당 없음 | PASS |',
      f'| G2 | HTTP200→200, 별도 포트 {gates["G2"]["ports"]} | 해당 없음 | 해당 없음 | PASS |',
      f'| G3 | {f(gates["G3"]["before"])}→{f(gates["G3"]["after"])} | '+f(s['baseline']['drums_only']['micro']['f1'])+'→'+f(s['selected']['drums_only']['micro']['f1'])+' | '+f(h['baseline']['drums_only']['micro']['f1'])+'→'+f(h['selected']['drums_only']['micro']['f1'])+' | FAIL: micro0.85/각0.75/곡평균0.80 |',
      f'| G4 | 0.737640→{f(gates["G4"]["after"])} | '+f(s['baseline']['band_mix']['micro']['f1'])+'→'+f(s['selected']['band_mix']['micro']['f1'])+' | '+f(h['baseline']['band_mix']['micro']['f1'])+'→'+f(h['selected']['band_mix']['micro']['f1'])+' | FAIL: micro0.75/각0.65/곡평균0.70 |',
      f'| G5 | 28곡/{gates["G5"]["measures"]}마디 오류0→0 | 해당 없음 | 해당 없음 | PASS |',
      '| G6 | 실제모델 API 4/4→4/4, raw 보정 보존 | 해당 없음 | 해당 없음 | PASS |',
      '| G7 | .446281/.279755/.566820/.594389/.635714 → '+vector(public['drums_only']['detail'],g7keys)+' | '+pair(s['baseline']['drums_only']['detail'],s['selected']['drums_only']['detail'],g7keys)+' | '+pair(h['baseline']['drums_only']['detail'],h['selected']['drums_only']['detail'],g7keys)+' | FAIL: 각0.60 |',
      '| G8 | .173333/.422018/.507772 → '+vector(g8['after'],tomkeys)+' | '+pair(s['baseline']['g8']['individual_toms'],s['selected']['g8']['individual_toms'],tomkeys)+' | '+pair(h['baseline']['g8']['individual_toms'],h['selected']['g8']['individual_toms'],tomkeys)+' | FAIL: 각0.60,n30 |',
      '| R1 | 아래4곡 각각 측정 | Lv1 두곡 아래 | Lv2 두곡 아래 | '+gates['R1']['gate']+': BPM±2% |',
      '| R2 | 아래4곡 각각 측정 | Lv1 두곡 아래 | Lv2 두곡 아래 | '+gates['R2']['gate']+': 마디±2/강박≤16분1칸 |',
      '| R3 | 아래 K/S/H | 조정용도 수치 보고 | Shut down 킥0.731293, 청록은통과 | '+gates['R3']['gate']+': 확인용 K≥.80/S≥.80/H≥.65 |',
      '| R6 | 청록Lv2 open/crash/필인 '+f(blue['before']['grid_f1']['open_hat']['f1'])+'/'+f(blue['before']['grid_f1']['crash']['f1'])+'/'+f(blue['before']['partitions']['fill']['micro']['f1'])+' → '+f(blue['after']['grid_f1']['open_hat']['f1'])+'/'+f(blue['after']['grid_f1']['crash']['f1'])+'/'+f(blue['after']['partitions']['fill']['micro']['f1'])+' | 해당 없음 | open n356/crash n18;ride n0/tom n4 | '+gates['R6']['gate']+': n≥10 항목 각각.50/필인전체.50 |', '',
      'G3/G4/G7/G8 전 항목에서 ROUND-02 최종값 아래로 내려간 항목은 없다. 목표·허용오차·원시 매칭·동결 목록/정답·테스트 기대값을 낮추지 않았다. G3/G4/G7/G8 CLI 실제 종료코드는 각각1이다. [명령·시간](../../verification/round-03-commands.json), [실제제품 전체](../../verification/round-03-final.json).', '',
      '필인 정의의 한계: A에서 동결한 Lv2 15마디는 고유 필인/브레이크7마디 외에 구간 종료의 정규 패턴8마디도 포함한다. 이 표시·정답·게이트 집계는 나중에 바꾸지 않았다. 자체 리뷰에서 식별한 고유 변형7마디만의 보조 micro-F1도 '+f(fill_diagnostic['before']['f1'])+'→'+f(fill_diagnostic['after']['f1'])+'로0.50 이상이다. 이는 사후 진단이며 선택/게이트 재정의에 쓰지 않았다. [별도 진단](../../verification/round-03-fill-diagnostic.json).', '',
      '| 곡·레벨·분할 | BPM 오차% 전→후 | 기보 마디(정답) 전→후 | 첫 강박 오차s 전→후 | K/S/H 격자 F1 전→후 |', '|---|---|---|---|---|']
    for row in real:
        a,b=row['before'],row['after']
        lines.append(f'| {row["song"]} Lv{row["level"]} {row["split"]} | {f(a["tempo_error_percent"])}→{f(b["tempo_error_percent"])} | {a["measure_count"]}→{b["measure_count"]} ({101 if row["song"]=="shutdown" else 88}) | {f(a["first_downbeat_error_seconds"])}→{f(b["first_downbeat_error_seconds"])} | '+pair(a['grid_f1'],b['grid_f1'],('kick','snare','hat'))+' |')
    lines += ['', '청록 Lv2 세부 오류는 open→closed 175건에서 '+str(blue['after']['errors']['confusion'].get('open_hat->closed_hat',0))+'건으로 줄었다. 분리 전후 전체 세부 F1은 B에서 Lv1 .590142→.932302/Lv2 .518600→.759655였으므로 기본 분리를 유지한다. 분리 전 FP는1064/1427, 분리 후80/393이다. 분리 후에도 오분류와 중복/여분 타격이 남고, 템포·첫 박·격자 한 칸 밀림이 주원인은 아니다.', '',
      '### 탐 한계와 약한 타격', '',
      '- 분리 전/후 정답 탐 시각의80~500Hz 우세 피크가±2반음 안에 유지된 수는 청록Lv1 4/4·Lv2 4/4, Shut down Lv1 58/68·Lv2 13/13이다. 그러나 이 피크가 실제 탐 기본음이라는 보장은 없으며, 킥/반주의 피크일 수도 있다. 청록Lv2 탐F1=0과 동시에 보존되므로 단순한 stem 음높이 소실만으로 설명할 수 없다. [진단](../../verification/round-03-tom-diagnosis.json).',
      '- 실제 정답은 청록 각4타격뿐인데 모델은12/9개를 낸다. 표본이 적거나 오검출이 섞인 음높이 군집은 존재하지 않는 탐을 만들거나 잘못된 순서를 만든다. 새 clean_peak도 실제Lv1 일부 탐을 악화시켰으므로 채택하지 않았다. 라이드는 청록 정답0회여서 이 곡으로 검출력을 입증할 수 없고 G7 고정세트의 낮은 수치를 유지해 보고한다.', '',
      '| 세트 | velocity | 전TP/n(재현율) | 후TP/n(재현율) |', '|---|---|---|---|']
    for name,values in parity['velocity'].items():
        for band in values['before']:
            a,b=values['before'][band],values['after'][band]
            lines.append(f'| {name} | {band} | {a["tp"]}/{a["reference"]} ({a["recall"]:.2%}) | {b["tp"]}/{b["reference"]} ({b["recall"]:.2%}) |')
    lines += ['', '약한 타격을 제외하지 않았다. 햇 세부 라벨 보정이라 기본3종·킥 누락·약한 타격 전체를 해결하지 못한다. 세기32 미만의 낮은 검출률은 계속 중요한 한계다.', '',
      '### 실행·자체 리뷰·보호', '',
      f'- 전체 테스트 {passed} passed, 실제 모델 E2E4/4. 추가 실제 HTTP로 두 곡×두 레벨4/4를 새 기본auto에서 실행했고 보정 전후 raw SHA가 같다. 독립 후보 재조합과 실제 제품 이벤트 사전 전체는 공개30곡+실제4곡 **34/34 정확 일치**다. [독립 대조·세기](../../verification/round-03-parity.json).',
      '- 새 테스트는 실제 합성 감쇠 신호의 닫힘/개방 분리, 심벌 잔향 오염 차단, 약한 velocity·타격 수·원시 시각 보존, 희소 탐 보수 처리, 참조 시계/프리롤/필인 분할과 오분류·한 칸 밀림이 점수에 가산되지 않음을 검증한다. ROUND-02의 알 수 없는 햇 세부 표기 호환도 회귀로 남겼다.',
      '- 각 곡·레벨에서 일반 패턴1마디와 필인1마디씩 실제 OSMD로 나란히 렌더링하고 픽셀을 확인했다. 곡당 레벨당2마디이며 모든 산출물은 `var/real/<곡>/compare/round03-*`에만 있다. [경로·구간 기록](../../verification/round-03-comparisons.json). iOS 실기기·실제 프린터 검증은 아니다.',
      '- 최초 B 실행의 PowerShell 표준오류 리디렉션은 라이브러리 경고를 NativeCommandError로 취급해 셸 종료1이었다. 두 레벨의 완전한 결과/원시/기보/분리전 파일과 완료 로그를 확인했고, 이후 모델을 다시 돌리지 않는 캐시 재집계를 정상 종료0으로 검증했다. 최종 게이트는 별도 subprocess 로그로 실제 종료값을 기록했다.',
      f'- 보호 파일{protections["protected_files"]}개·참조4개·원본9개 SHA 불변, 프런트 diff0, 지시서 diff0. main은2fe58a5 유지, var 추적0, 사용자8000 PID36972/HTTP200 유지. 시스템 설정·다른 폴더·다른 환경 변경 없음. [보호 검증](../../verification/round-03-protections.json). GPU와 전체 테스트는 순차 실행했다.', '',
      '### 미세조정 권고안 (이번 회차에는 실행하지 않음)', '',
      '- **권고: 별도 승인 회차에서 기존 ADT_STR tau-0.8의 소규모 도메인 적응 실험.** 주력 교체·학습·가중치 변경은 이번에 하지 않았다. 후처리는 이미 존재하는 타격의 라벨을 일부 고치지만, 미검출 라이드·약한 타격·잘못 생성된 탐을 안정적으로 복원하지 못한다. [공식 ADT_STR](https://github.com/pier-maker92/ADT_STR)은24kHz·2.56초 입력과 학습 스크립트를 제공하며, [저자 논문](https://arxiv.org/abs/2601.09520)은 합성 음색과 실제 음원의 도메인 차이를 다룬다.',
      '- 데이터는 E-GMD **공식 train** 중20시간 정도의 첫 실험으로 시작하되, 현재 G3/G4/G7/G8의 모든 performance ID와 그 다른 키트 렌더링·조각까지 제외한다. 별도 train 내부 검증을 사전 고정하고, 라이브 녹음/약한 velocity/ride/openHH/탐 및 원음↔고정 Demucs stem 쌍을 균형 있게 포함한다. 공식 E-GMD는 train341.4시간/819개 고유 시퀀스이며 원래 분할을 유지한다. [공식 E-GMD](https://magenta.tensorflow.org/datasets/e-gmd). 사용자 판매 악보·영상과 두 평가 곡은 학습에 사용하지 않는다.',
      '- 4070Ti12GB에서 batch1~4·혼합정밀도·gradient accumulation을 검토하되, 승인 뒤100~500스텝으로 메모리·초/스텝을 먼저 측정한다. 현재 소스 학습 설정은 batch64/외부 Linux 경로/합성 Lakh 로더이므로 그대로 실행할 수 없다. E-GMD audio+MIDI 로더·정확한26종 토큰 변환·기존 체크포인트 초기화·로그 로컬화가 필요하다.',
      '- **예산 추정(미측정)**: 데이터 어댑터/누출 점검1~2일,20시간×약3epoch 첫 실험 GPU8~24시간, 최종 확인 수시간. 실제 초/스텝·OOM 여부를 측정하지 않았으므로 보장값이 아니다. 이번 측정은 추론 성능이며 학습 시간을 증명하지 않는다.',
      '- **향상 가설(미검증)**: 기본 micro +0.02~0.05, 취약 세부 F1 +0.05~0.15 정도를 연구 목표로 잡을 수 있다. 근거는 현 후처리만으로 openHH가0.566820→0.588235까지 오른 반면 라이드0.279755·스몰탐0.173333·약한 타격은 그대로라는 오류 분해와 실제 음색에 대한 학습 필요성이다. 이 수치는 예측 보장이나 논문에서 입증한 이 프로젝트의 향상량이 아니며,0 또는 음수일 수 있다. 독립 학습 검증으로 고른 체크포인트 한 번만 고정 확인 세트에 평가하고 미달을 그대로 보고해야 한다.', '',
      '### 남은 우려·사용자 결정', '',
      '- G3/G4/G7/G8와 Shut down Lv2 킥R3는 FAIL이다. 개선된 초안으로 계속 쓸지, 별도 미세조정 실험 예산/데이터 준비를 승인할지는 사용자 결정이다. 이번 결과로 목표를 낮추거나 FAIL을 PASS로 바꾸지 않았다.',
      '- 사용자 업로드로 확인한 청록 Lv1의 기본·세부 격자 F1은 이번 햇 보정에서 그대로다. Lv1에는 closed→pedal 오분류20건과 여분 타격이 남는다. 개선은 주로 Lv2 오픈 햇 구분이며, 사용자 파일의 체감 불일치 전체를 해결했다고 주장하지 않는다.',
      '- Lv1/Lv2는 같은 곡의 레벨 차이여서 완전한 독립 확인이 아니다. 수기 정답도 독립 재검수되지 않았다. 청록은 모든88마디/모든필인을 포함했지만, Shut down은 ROUND-02에서 동결한 애매한 마디·비정량 꾸밈음 제외를 그대로 물려받는다. 새 곡으로 다시 확인할 필요가 있다.',
      '- 청록 라이드 n0/탐 n4는 R6의10타격 조건을 충족하지 않는다. 오픈햇·크래시·필인 통과가 탐·라이드 해결을 뜻하지 않는다. 고역 잔향 규칙도 새로운 키트·심벌 동시타격에서 오분류할 수 있다. 긴 쉼·템포 변화와 기존 가장 긴 연주 구간 휴리스틱 한계도 남는다.',
      '- 8000번 서버는 재시작하지 않았다. 새 Python 변경을 적용할 재시작 시점과 iPhone/iPad Safari·실제 인쇄 확인은 사용자 몫이다. 프런트 디자인은 그대로다. PR·merge 없음.', '',
      '### push한 커밋', '', '아래는 최종 보고 커밋 직전 목록이다. 최종 문서/수치 커밋은 마지막 응답에 별도로 적는다.', '', '```text',
      subprocess.check_output(['git','log','--reverse','--format=%h %s','2fe58a5..HEAD'],text=True).strip(), '```', '']
    path=ROOT/'docs/ai/results/ROUND-03.md'
    previous=path.read_text(encoding='utf-8').split('## C:')[0].split('## C·D')[0].rstrip()+'\n'
    previous=previous.replace(previous.splitlines()[0],f'즉시 보고: A→B→C→D 완료. G1 {passed}/G2 200/G5 오류0/G6 4/4/R1/R2/R6 PASS; G3/G4/G7/G8/R3 FAIL. 확인용 재선택 없음, 8000·보호 파일 보존.')
    path.write_text(previous+'\n'+'\n'.join(lines),encoding='utf-8')
    print({k:v['gate'] for k,v in gates.items()})

if __name__=='__main__':main()
