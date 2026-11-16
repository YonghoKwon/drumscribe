"""Render measured REVIEW-B results into the existing Korean result document."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
report = json.loads((ROOT/'evaluation/results/review-b.json').read_text(encoding='utf-8'))
candidates = report['candidates']
chosen = report['selected_on_even_performances']
selected = candidates[chosen]
baseline = candidates['baseline']
f = lambda v: f'{v:.6f}'
parts = ['\n### B. 정확도 원인 조사 — 측정 전용\n']
parts += ['사전 고정 프로토콜 `67aeded` → 공개 API 28곡 측정 → upstream 평가/추론 음량 처리 차이를 확인하고 정규화 비교를 `a3b2392`로 추가 선커밋 → 변형 측정. 두 프로토콜은 원본을 보존했다. 주력 tau-0.8·모든 게이트·±50ms·일대일 매칭·정답/곡 목록은 변경하지 않았다.\n',
          '모든 추론은 RTX 4070 Ti CUDA에서 한 번에 한 프로세스로 실행했다. Python은 기존 drumscribe 환경, source sys.path 로딩만 사용하며 새 전역/환경 패키지 설치는 없다. 밴드는 기존 고정 htdemucs 분리 출력(원시 cache의 source)과 그 SHA256을 검증해 모든 채보기에 동일하게 제공했다. 정답 stem을 사용하지 않았다. 공개 API의 MIDI 저장 전 raw decode를 캡처해 MIDI tick 반올림이 게이트 매칭에 영향을 주지 않게 했다. ADTOF도 공식 return_activations와 기본 PeakPicker에서 나온 원시 100 fps onset을 사용했다.\n',
          '#### 한 표 비교\n',
          (ROOT/'evaluation/results/review-b.md').read_text(encoding='utf-8'),
          'baseline=기존 raw cache, public08=공개 파일 API, length1024=토큰 한도만 1024, batch1=배치만 1, tau04/06=공개 다른 학습 변형, peak08=upstream 평가 코드와 같은 전체 음원 peak 정규화, hybrid=계산한 결합이다. tau는 학습 데이터 유사도 설정이며 검출 임계값을 내린 실험이 아니다.\n',
          '공통 5종은 기보 대상 kick/snare/hat/tom/cymbal family이며 대응은 review-b-protocol.json에 선고정했다. 3종 게이트의 범위는 기존 그대로다. ADTOF의 대표 MIDI pitch 47·42·49는 각각 탐·하이햇·심벌 family를 뜻하며 개별 mid tom·closed hat·crash 정답을 맞혔다고 보지 않는다. ADTOF의 G7은 미지원 FAIL이다.\n',
          '#### 공개 경로와 입력·chunk 점검\n']
parts += ['| 세트 | raw 이벤트 정확 일치 | chunk | EOS 없는 512 한도 도달 | 준비 파형 최대 절대차 |', '|---|---:|---:|---:|---:|']
for name,v in report['integration'].items():
    parts.append(f'| {name} | {v["exact_tracks"]}/{v["total_tracks"]} | {v["chunks"]} | {v["limit_without_eos"]} ({100*v["limit_without_eos"]/v["chunks"]:.2f}%) | {v["max_prepared_waveform_difference"]:.9g} |')
parts += ['\n전 곡의 공개 API 전처리·raw 예측 fingerprint와 기존 fingerprint가 일치한다. 비공개 메서드를 부르는 우리 wrapper의 별도 통합 버그는 확인되지 않았다. 원본 E-GMD는 44.1 kHz mono, 밴드 분리 출력은 44.1 kHz stereo이며 모델은 24 kHz mono, 2.56초 비중첩 chunk, 마지막 zero padding, 기본 batch8/max_length512이다. 드럼은 준비 파형 차이0, 밴드는 resample/mono 순서에 따른 부동소수 오차만 있고 raw 이벤트 차이는 없다. 공개 API에는 음량 정규화가 없다. upstream 평가 Dataset은 resample 뒤 `audio / abs(audio).max()`를 사용한다. 이 차이는 측정 조건 차이이며 명백한 우리 wrapper 오류로 단정해 주력을 바꾸지 않았다.\n',
          '| 세트/설정 | chunk 한도 도달 | 한도 chunk의 decoded / unique 노트 | 한도 chunk 마지막 onset 평균(s) | 채보+입력진단 소요(s) |', '|---|---:|---:|---:|---:|']
for candidate in ('public08','length1024','batch1','tau04','tau06','peak08'):
    for name in ('drums_only','band_mix'):
        value = candidates[candidate][name]
        stats = value['sampling']
        unique = stats['capped_unique_decoded_notes']
        parts.append(f'| {name}/{candidate} | {stats["capped_without_eos"]}/{stats["chunks"]} | {stats["capped_decoded_notes"]} / {unique if unique is not None else "미캡처"} | {stats["capped_last_onset_mean"]:.3f} | {value["all"]["seconds"]:.3f} |')
parts += ['\n한도에 도달한 일부 chunk에서는 같은 (시각, pitch, velocity) 토큰이 반복된다. length1024의 마지막 24개 토큰과 고유 노트 개수 예시는 review-b.json sampling에 보존했다. 전체 곡 뒤쪽의 일괄 잘림과 달리, 특정 chunk 내부에서 진행을 멈추는 양상이다. 시간 증가는 이 GPU·배치·진단 부가 작업 조건의 측정이며 다른 API의 순수 처리속도 비교로 일반화하지 않는다.\n',
          '#### 라이드와 밀도·경계 진단\n',
          '라이드 정답 686회는 Roland 51=593, 53(벨)=82, 59=11이다. 고정 upstream의 GM 51/53/59→reduced48 및 ADT_PITCH[48]=ride가 일치한다. 학습 vocabulary는 bow/edge/벨을 개별 클래스로 두지 않고 ride 하나로 묶는다. 현재 모델의 reduced48 출력은 2회뿐이다. 아래 혼동은 동일 클래스 매칭을 먼저 예약하고 남은 교차 클래스만 ±50ms로 연결한 진단이며, 동시 타격에서 인과적 음원 식별은 불가능하다. 게이트 TP를 늘리지 않는다.\n']
ride = report['diagnostics']['drums_only']['confusion_detail']['ride']
parts += ['| 라이드 정답→예측 | 타격 수 |', '|---|---:|']
for label,n in ride.items():
    parts.append(f'| {label} | {n} |')
parts += ['\n| 세트 | 조건 | 정답 / 같은 세부 클래스 TP | 재현율 |', '|---|---|---:|---:|']
for name,diag in report['diagnostics'].items():
    for key,v in diag['recall_bins'].items():
        parts.append(f'| {name} | {key} | {v["reference"]} / {v["tp"]} | {v["recall"]:.6f} |')
parts += ['\n위 진단의 밀도는 정답 모든 악기의 정수 1초 구간 타격 수, 경계는 2.56초 경계에서 50ms 이내, velocity_0/1/2/3은 0–31/32–63/64–95/96–127이다. 같은 세부 클래스 일대일 TP로 재현율을 집계하므로 앞선 클래스 무관 검출률과 직접 혼용하지 않는다. capped_chunk는 공개08에서 한도에 도달한 chunk이다. 상관은 원인 확정과 구분한다. 파형·학습 one-shot 원본의 라벨 정확도를 직접 감사하지 않았으므로 나머지 음색/도메인 차이는 가설로 남긴다.\n',
          '#### 클래스·세부 악기와 고정 검증 절반\n',
          '| 구성 | 세트 | 킥 F1 | 스네어 F1 | 하이햇 F1 | 크래시 | 라이드 | 오픈 HH | 클로즈 HH | 탐 | 3종 게이트 / G7 |', '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
for candidate,value in candidates.items():
    for name in ('drums_only','band_mix'):
        v = value[name]['all']
        detail = [f(v['detail'][key]['f1']) for key in ('crash','ride','open_hat','closed_hat','tom')] if candidate != 'adtof' else ['미지원']*5
        parts.append('| '+' | '.join([candidate,name,*[f(v['basic'][key]['f1']) for key in ('kick','snare','hat')],*detail,v['gate3']+' / '+(v['G7'] if name=='drums_only' else '보고 전용')])+' |')
parts += ['\n분할은 `SHA256(performance UTF-8)` 정수의 짝수=선택, 홀수=검증이다. 드럼 11/9곡, 밴드 4/4곡이며 같은 연주의 드럼·밴드는 같은 쪽이다(고유 연주 11/9개). 선택은 전체 후보의 **선택 절반 3종 micro-F1** 하나로만, 동률은 선고정 후보 순서로 결정했다. 검증 절반에서 후보/임계값을 다시 고르지 않았다. 작은 기존 평가 세트 내부 분할이며 독립 외부 데이터의 일반화 증명은 아니다.\n',
          f'선택된 ADT 설정은 **{chosen}**. 선택 절반 F1={f(selected["pooled"]["selection"]["micro3"]["f1"])}, 검증 절반 F1={f(selected["pooled"]["holdout"]["micro3"]["f1"])}. 기존 검증 F1={f(baseline["pooled"]["holdout"]["micro3"]["f1"])}.\n',
          '| 세트 | 기존 검증 3종 F1 | 선택 설정 검증 3종 F1 | 차이 |', '|---|---:|---:|---:|']
for name in ('drums_only','band_mix'):
    old,new = baseline[name]['holdout']['micro3']['f1'],selected[name]['holdout']['micro3']['f1']
    parts.append(f'| {name} | {old:.6f} | {new:.6f} | {new-old:+.6f} |')
parts += ['\n#### 결합 가능성·권고와 사용자 결정\n',
          'hybrid는 저장된 예측을 이용한 계산만 했다. 기본 검출은 ADTOF의 kick/snare/hat, tom/cymbal은 기존 ADT 유지. ADTOF snare/hat 시각마다 ±50ms 안의 가장 가까운 ADT 같은 family subclass를 복사하고, 없으면 snare/closed_hat으로 고정했다. 정답을 subclass 선택에 사용하지 않았고 시각을 정답으로 옮기거나 일치 허용을 늘리지 않았다. 제품 경로에 결합을 구현하지 않았다.\n']
for candidate in ('baseline',chosen,'adtof','hybrid'):
    v=candidates[candidate]['pooled']['holdout']
    parts.append(f'- {candidate}: 검증 3종 micro={f(v["micro3"]["f1"])}, 5종 micro={f(v["micro5"]["f1"])}.\n')
parts += [f'\n**권고 1 — 다음 승인 작업의 첫 개선은 전체 음원 peak 정규화.** 기존 26종/CC BY-SA 주력을 유지하는 후보 중 선택 절반에서 고른 {chosen}는 드럼/밴드 전체 3종 F1을 {f(baseline["drums_only"]["all"]["micro3"]["f1"])}/{f(baseline["band_mix"]["all"]["micro3"]["f1"])}에서 {f(selected["drums_only"]["all"]["micro3"]["f1"])}/{f(selected["band_mix"]["all"]["micro3"]["f1"])}로 높인다. 검증 pooled F1 증가도 {selected["pooled"]["holdout"]["micro3"]["f1"]-baseline["pooled"]["holdout"]["micro3"]["f1"]:+.6f}여서 단순 선택 절반 이득에 그치지 않는다. 다만 G3/G4/G7은 여전히 FAIL이며, 이것만으로 완료 기준을 충족한다고 권하지 않는다. 이번에는 채택하지 않았다.\n',
          '**권고 2 — 토큰 한도 확대·배치 변경·tau 일괄 교체는 우선하지 않음.** 1024는 드럼/밴드 F1 증가가 +0.000688/+0.002125에 그치고 약 275.1→1025.3초로 느려졌다. batch1은 F1이 같고 약325.3초였다. tau0.4/0.6은 드럼 라이드 F1 0.406889/0.450648로 개선하나 기본 3종 F1 0.552932/0.522753로 악화하고 검증 pooled F1도 기존보다 낮다. 따라서 단순 주력 교체는 권하지 않는다. 반복 디코딩·음색 차이의 후속 개선은 별도 설계가 필요하다.\n',
          '**권고 3 — ADTOF는 비상업 5종 경로의 별도 선택지.** 드럼/밴드 3종 F1 0.705250/0.755803, G4의 클래스/곡평균 조건까지 실험상 PASS이나 G3는 FAIL이고 G7은 미지원이다. 고정 결합은 기본3종 이득을 그대로 유지하고 closed-HH F1을 드럼0.691205/밴드0.749776로 높이지만, 5종 F1은 ADTOF 단독0.722855/0.736542보다 낮은0.649437/0.683161이다. 세부 분류가 더해졌다는 이유로 정확도가 더 좋아졌다고 채택하지 않는다. 상업 용도 및 라이선스 명확화가 필요한 상황에서는 선택하지 않는다.\n']
parts += ['\n권고의 채택 여부·기존 정확도 미달 수용·약한 타격 처리 정책은 사용자 결정이다. 모든 실제 게이트는 전체 타격 기준이고 velocity 하한을 적용하지 않았다. 모델/설정 변경은 다음 승인된 작업에서만 수행한다. ADTOF 활용은 CC BY-NC-SA 4.0 비상업 제약 및 포트 자체 코드 라이선스 명확화가 필요하며, 5종만으로 G7 세부 구분을 충족하지 못한다. 방화벽·인증서·iOS Safari·실프린터 검증도 사용자 확인으로 남긴다.\n',
          '#### 재현·보호 증거\n',
          '비교 명령: `python scripts/review_b_run.py` (모든 비교를 순차 실행, 완료 raw cache가 있으면 해시 검증 후 재사용), `python scripts/review_b_report.py`, `python scripts/review_b_verify.py`. 최초 실행은 original runner의 public08/length1024/batch1/tau04/tau06/adtof 순서 뒤 peak08을 별도 순차 실행했다. public08의 최초 PowerShell stderr 리다이렉션은 warning을 NativeCommandError로 감싸 종료1을 표시했으나 28개 결과는 모두 생성됐고, subprocess runner의 해시 확인 재실행은 정상 종료0이었다(추론 재실행 없음). 준비 단계의 source·weights hashes는 review-b-protocol.json, 각 실행 종료코드·시간은 review-b-commands.json, 최종 CLI/회귀/보호 검사는 review-b-final.json에 있다.\n',
          '최종 검증 완료: 기존 `evaluation.run` 3개 CLI를 cache-only로 재실행해 G3 0.584036/G4 0.618014/G7 FAIL 종료1을 확인했다. B 뒤 매칭·매핑·고정 자산·기보 회귀 **17 passed, 1.09s**, report의 기존 TP/FP/FN·클래스·G7 수치 완전 일치 assertion도 PASS다. A의 전체29 테스트·실제 E2E/health 증거와 이 선택 회귀 검사를 구분한다. ADT 주력 가중치 실제 SHA256, ADTOF strict CPU weight 키·shape 검사도 PASS다. instruction 원문, frozen manifests/references, 원래 PROTOCOL, matching 코드, production transcriber/runtime/model configs를 FIX-A 기준과 비교해 불변을 확인했고, Python 구문·git diff --check·보호 아티팩트/비밀 패턴 검사도 모두 PASS다. 음원·모델·MIDI·업로드·개인키·토큰을 커밋하지 않았다. `main` 직접 변경·PR 생성·병합은 없다.\n',
          '작업 도중 외부에서 추가된 미추적 `docs/ai/ROADMAP.md`는 수정·스테이징·커밋하지 않고 보존했다. 한국어 보고는 PowerShell stdin을 경유하지 않고 UTF-8 파일에서 작성·검사했다.\n',
          '출처: [고정 ADT 공개 API](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/adt_transcriber.py), [평가 입력 처리](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/data_modules/eval_dataset.py), [학습 instrument mapping](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/utils/mapping_utils.py), [공개 변형](https://huggingface.co/Pierfrancesco/adt-str), [ADTOF 포트](https://github.com/xavriley/ADTOF-pytorch/tree/85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9), [ADTOF 원 라이선스](https://github.com/MZehren/ADTOF).\n']
result = ROOT/'docs/ai/results/ROUND-01.md'
text = result.read_text(encoding='utf-8').split('\n### B. 정확도 원인 조사')[0]
result.write_text(text+'\n'+'\n'.join(parts), encoding='utf-8')
