# ROUND-FIX1 결과

`feat/round-fix1-grading`에서 구간 채점과 요청 규격, 손상된 상태의 서버 복구, 지정된 외부 자료 의존 시험 12개의 조건부 건너뜀을 커밋했다. 2단계 채점 후보는 T3가 미달해 [패치](../../../var/qa/round-fix1/stage2-candidate.patch)로 보존했다. 3단계 악기 변경은 진행하지 않았다.

## 게이트

정확 연주 시험에는 기존 테스트의 타격 이벤트를 재사용했다. 난수 시드 7, 13, 23, 37, 53에서 표준편차 5ms의 타격 시각 흔들림을 적용했다. 표는 커밋된 브랜치 기준이며, 보류한 2단계의 계측 결과도 함께 적었다.

| 게이트 | 판정 | 결과 |
|---|---|---|
| R1 | PASS | 단일 빠르기 9개 경우 × 5시드에서 main과 음별 판정이 같고 오차 차이 0.1ms 이하. 보류 후보에서도 기존 호출과 마디 정보를 넘긴 호출 모두 통과했다. |
| R2 | PASS | 지정된 기존 6개 시험 파일의 46개 테스트 통과. 기존 판정 기대값 변경 0건. |
| P1 | PASS | 9~16마디에서 110/110음이 맞았으며 구간 밖 음, 안 침, 더 침 모두 0. 준비 타격이 있는 경우와 시각 힌트를 생략한 경우를 확인했다. |
| P2 | PASS | 반복 리듬 8마디 104/104음, 1마디 13/13음, 2마디 26/26음. 더 침은 모두 0. 음 1개가 있는 마디만 선택하면 기존 8음 미만 안내가 나왔다. |
| P3 | PASS | 9~12마디 52/52음이 맞았으며 13~16마디 52음 모두 안 침. |
| P4 | PASS | 시작 시각 ±0.3초에서 각각 104/104음이 맞았고 더 침 0. |
| T1 | FAIL | 브랜치에 미반영. 후보에서는 4가지 빠르기 변화 × 5시드 모두 392/392음이 맞았고 더 침 0. |
| T2 | FAIL | 브랜치에 미반영. 후보에서는 3/4, 6/8, 2/4가 포함된 4/4, 못갖춘마디 × 5시드에서 각각 336, 168, 214, 210음 모두 맞았고 마디별 집계가 일치했다. |
| T3 | FAIL | 후보 30건 중 29건 통과. 120%의 시드 37에서 191/192음이 맞았다. 틱 82의 닫힌 하이햇이 19.8ms 늦게 판정됐다. |
| T4 | FAIL | 브랜치에 미반영. 후보의 구간 + 3/4 + 빠르기 변화 5시드 모두 84/84음이 맞았고 더 침 0. |
| S1 | FAIL | 보류 후보가 늦음과 빠름에서 시드별 95% 기준에 미달했다. 추가 타격도 45건 중 5건이 미달했다. main 비교는 아래 표에 기록했다. |
| I1 | FAIL | 2단계 중단에 따라 3단계 구현 및 검증을 진행하지 않았다. |
| A1 | PASS | 정상, 생략, 오류 입력 12개, 버전 불일치 409를 확인했다. 대기 중 버전을 4에서 5로 바꿨을 때 버전을 지정한 요청은 버전 4, 생략한 요청은 버전 5로 채점했다. |
| A2 | PASS | Chrome 가짜 마이크 전체·구간·반복 70%, 자동 맞춤·맞춤 없음·수동 파일의 6개 경로를 확인했다. 마이크의 독립 `MediaRecorder.start` 이벤트 관측값 및 파일 기준값과의 차이는 최대 0초였다. 시작 뒤 화면 값을 바꿔도 시작 시점의 값이 전송됐다. 파일 자동 맞춤 응답과 정밀 점검 응답은 시험용으로 고정했다. |
| D4 | PASS | 격리 서버 8887 기동과 건강한 작업·PDF 목록을 확인했다. 깨진 JSON, 빈 파일, 필수 값 누락, 비유한 수를 담은 파일 16개가 모두 404를 반환하고 SHA-256가 유지됐다. 손상된 하위 기록을 가진 작업과 PDF 악보의 삭제는 API 시험에서 409로 차단됐다. |
| Z1 | FAIL | 전체 pytest는 289 통과, 81 실패, 3 설정 오류, 13 건너뜀. 81건은 보류한 마디 정보를 요청하는 시험이고, 3건은 범위 밖 T2 디코드 시험의 체크포인트 부재다. Node는 `tests/*.mjs` 20개 모두 종료 코드 0. |

T3의 해당 타격에는 약 18.8ms의 흔들림이 실제로 들어갔다. 144 BPM에서 기존 공식이 허용하는 오차는 약 18.75ms다. main도 같은 타격을 늦음으로 판정했다. 허용폭과 탐색 범위를 바꾸지 않았으며 채점 후보를 작업 브랜치에 커밋하지 않았다.

### S1 상세

P1, T1의 4개 빠르기, T2의 4개 마디 구성에서 유형마다 45건을 비교했다. 검출률은 주입한 오류 전체에서 해당 상태로 검출한 비율이다. 각 행 오른쪽에는 시드·상황별 최저 검출률과 다른 음의 판정이 바뀐 최대 비율을 적었다. 모든 개별 시험에서 검출률 95% 이상, 다른 음 변화율 1% 이하여야 한다.

| 주입한 오류 | main 검출률 | 후보 검출률 | main 최저 검출률 / 다른 음 최대 변화율 | 후보 최저 검출률 / 다른 음 최대 변화율 |
|---|---:|---:|---:|---:|
| 스네어 +60ms | 43.40% | 64.88% | 0% / 87.50% | 48.61% / 0% |
| 킥 −60ms | 51.91% | 71.51% | 0% / 100% | 40.91% / 0% |
| 10% 누락 | 66.92% | 100% | 0% / 16.71% | 100% / 0% |
| 추가 타격 10음 | 100% | 97.78% | 100% / 50% | 80% / 0% |

## 실행과 증거

Python은 `C:/Users/ho270/anaconda3/envs/drumscribe/python.exe`를 사용했다. `CUDA_VISIBLE_DEVICES=-1`로 실행했다. 첫 API 시험의 앱 시작 과정에서 기존 HTDemucs 초기화가 가중치 84,025,440바이트와 부속 캐시를 내려받았다. 해당 작업 중 생성된 파일 5개를 확인해 지웠고, 이후 실행에 `HF_HUB_OFFLINE=1`과 `TRANSFORMERS_OFFLINE=1`을 설정했다.

| 명령 | 증거 |
|---|---|
| `python tests/test_round_fix1.py`를 채점 코드 변경 전 실행 | [main 기준 45건](../../../var/qa/round-fix1/main.json), [기존 결함 재현 수치](../../../var/qa/round-fix1/main_repro.json) |
| `python -m pytest -q tests/test_round_fix1.py --tb=short`를 채점 코드 변경 전 실행 | 121 실패, 5 통과. 신규 계약·마디 정보 인자가 없던 상태를 확인했다. [0단계 기록](../../../var/qa/round-fix1/stage0.log) |
| `python -m pytest -q tests/test_round_fix1.py tests/test_practice.py tests/test_practice_subtick.py tests/test_file_alignment.py tests/test_score_take.py tests/test_round09_practice.py tests/test_beat_check.py --tb=short`를 후보에 실행 | 172 통과, T3 1건 실패. [2단계 기록](../../../var/qa/round-fix1/stage2.log) |
| `python var/qa/round-fix1/strictness.py` | [S1 개별 수치](../../../var/qa/round-fix1/strictness.json) |
| `node var/qa/round-fix1/browser.mjs` | [Chrome 양식 관측값](../../../var/qa/round-fix1/browser.json) |
| `node var/qa/round-fix1/d4-server.mjs` | `scripts/isolated_server.py`, 포트 8887 사용 후 종료. [HTTP 상태 및 해시 결과](../../../var/qa/round-fix1/d4-server.json) |
| `python -m pytest -q`에 구간·API·복구 및 회귀 시험을 지정하고 보류 후보에만 적용되는 케이스를 제외 | 최종 브랜치 105 통과. [대상 시험 결과](../../../var/qa/round-fix1/final-targeted.log) |
| `python -m pytest -q -rs --tb=short` | [전체 pytest](../../../var/qa/round-fix1/pytest-final.log) |
| `Get-ChildItem tests -Filter *.mjs`로 열거한 파일마다 `node <file>` | [Node 20개 실행 결과](../../../var/qa/round-fix1/node-summary.log) |
| `git apply --check var/qa/round-fix1/stage2-candidate.patch` | 커밋된 코드에 후보를 적용할 수 있는지 확인했다. |

### 건너뛴 시험 13개

| 파일과 시험 | 없는 경로 |
|---|---|
| `test_e2e.py` 실제 업로드 `drums_only-drums`, `drums_only-auto` | `evaluation/datasets/egmd/audio/drummer5/eval_session/7_pop-groove7_138_beat_4-4_16.wav` |
| `test_e2e.py` 실제 업로드 `band_mix-band`, `band_mix-auto` | `evaluation/datasets/band_synthetic_fix_a/audio/synthetic-01.wav` |
| `test_dataset.py` `test_frozen_reference_manifest_and_assets_agree` | `evaluation/datasets/egmd/audio/drummer5/eval_session/7_pop-groove7_138_beat_4-4_16.wav` |
| `test_dataset.py` `test_frozen_band_fallback_has_eight_distinct_performances_and_fixed_gains` | `evaluation/datasets/band_synthetic_fix_a/audio/synthetic-01.wav` |
| `test_mapping.py` `test_every_frozen_egmd_pitch_is_supported_and_matches_original_midi` | `evaluation/datasets/egmd/midi/drummer5/eval_session/7_pop-groove7_138_beat_4-4_16.midi` |
| `test_mapping.py` `test_all_26_adt_outputs_match_pinned_upstream` | `var/models/adt-str-source/utils/mapping_utils.py` |
| `test_training.py` `test_roland_training_roundtrip_agrees_with_evaluation`, `test_training_boundary_no_duplicate_or_lost_hits`, `test_complete_clean_chunks_preserve_weak_hits_and_reject_contaminated_guard` | `var/models/adt-str-source/modules/midi_tokenizer.py` |
| `test_notation.py` `test_all_evaluation_songs_have_complete_measures` | `var/evaluation/drums_only_fix_a/60121bfc28a6570a/drummer5__eval_session__7_pop-groove7_138_beat_4-4_16.musicxml` |
| `test_round_t1_real.py` `test_f5b_synthetic_clock_when_available` | `var/qa/round-f5b/probe.json` (기존 건너뜀) |

`test_round_t2_decode.py`의 3개 설정 오류는 공통으로 `var/models/adt-str/setting-tau-0.8/model.safetensors` 부재에서 발생했다. 해당 시험과 모델 로더가 main 5385673과 동일함을 확인했다. 이 시험 파일은 지시서의 12개 범위에 들어 있지 않아 건너뜀을 추가하지 않았다.

## 커밋과 남은 결정

- `c6e85d7` 원문 지시서
- `a1d06d6` main 기준 입력과 신규 재현 시험
- `0207479` 구간·시작 정보와 악보 버전 고정
- `bba0042` 손상 상태의 기동·조회·삭제 처리
- `2e60e47` 지정된 12개 시험의 자료 부재 처리
- `0fb40ce` 불완전한 하위 기록과 비유한 JSON 수에 대한 삭제·조회 보완

실제 드럼 녹음, 실제 평가 음원·모델을 쓰는 전사, 3단계 악기 채점, Claude 최종 검수는 수행하지 않았다. T3의 정확 연주 생성 조건에서 허용폭보다 큰 타격 흔들림을 어떻게 다룰지와 S1의 미달 처리를 정하면 2단계 후보를 이어갈 수 있다.

사용한 모델은 Codex의 GPT-6 계열이다. 지시서에 적힌 세부 모델명과 추론 강도는 실행 환경에서 확인하지 못했다.

## 2차 결과 · 8절 승인 기준

보존한 2단계 후보를 적용해 가변 빠르기에서 마디별 연주 속도로 한 16분음의 실시간 길이를 계산했다. 이 길이로 채점 허용폭과 타격 짝짓기 범위를 정했다. 차이나·스플래시·라이드 벨은 심벌 계열에 추가했다. 녹음 시작을 기다리다가 마이크 연결이 끊기거나 3초 안에 시작 이벤트가 오지 않으면 오디오를 닫고 화면 잠금을 해제한다.

| 게이트 | 판정 | 2차 결과 |
|---|---|---|
| R1 | PASS | 9개 연주 × 5시드에서 main과 음별 판정이 일치했고, 기존 호출과 마디 정보를 전달한 호출 모두 오차 차이 0.1ms 이하. |
| R2 | PASS | 기존 6개 시험 파일 46개 통과. 기존 채점 기대값 수정 0건. |
| P1 | PASS | 시드별 9~16마디 110/110음. 준비 소리를 넣은 경우와 시각 힌트를 생략한 경우를 확인했다. 구간 밖 채점, 안 침, 더 침 0. |
| P2 | PASS | 시드별 반복 8마디 104/104음, 1마디 13/13음, 2마디 26/26음. 8음 미만은 기존 문구로 안내했다. |
| P3 | PASS | 시드별 9~12마디 52/52음이 맞았고 13~16마디 52음이 모두 안 침. |
| P4 | PASS | 시작 시각 ±0.3초에서 각각 시드별 104/104음이 맞았고 더 침 0. |
| T1 | PASS | 빠르기 변화 4종 × 5시드 모두 392/392음이 맞았다. |
| T2 | PASS | 3/4, 6/8, 2/4가 포함된 4/4, 못갖춘마디에서 시드별 336, 168, 214, 210음 모두 맞았고 마디별 집계가 일치했다. |
| T3 | PASS | 6가지 속도 × 5시드의 허용폭 안 5,759음이 모두 맞았다. 허용폭을 넘은 1음은 늦음이었다. |
| T4 | PASS | 구간 + 3/4 + 빠르기 변화에서 시드별 84/84음이 맞았다. |
| T5 | PASS | 빠르기 변화 4종 × 5시드의 비교에서 20건 모두 판정 일치율 100%. 비교 대상 총 3,920음. |
| S1 | PASS | 45개 연주에서 상대 오차의 최저 검출률은 늦음 98.61%, 빠름 95.45%, 누락 100%. 다른 음의 판정 변화는 최대 0%. 60ms 어긋남에서 맞음 0. 구간 안 추가 타격 450개를 검출했고, 구간 밖 90개는 집계에서 제외했다. |
| I1 | PASS | 악기 3종 × 5시드에서 맞음·안 침·더 침을 구분했다. `test_score_take`와 `test_file_alignment`를 함께 실행했다. |
| A1 | PASS | 정상·생략·오류 12종·버전 불일치 409를 확인했다. 대기 중 수정했을 때 버전 지정 요청은 접수 버전, 생략 요청은 최신 버전으로 채점했다. |
| A2 | PASS | 헤드리스 Chrome에서 전체·구간·반복 70% 마이크와 자동 맞춤·맞춤 없음·수동 맞춤 파일을 확인했다. 시작 시각 차이는 최대 0초. 자동 맞춤과 정밀 점검의 응답은 시험용으로 고정했다. |
| 추가 확인 | PASS | 마이크 연결 끊김 50ms, 시작 이벤트 미수신 3.06초, 시작 함수 예외 45ms에 화면 잠금이 풀렸다. 세 경우에서 오디오 컨텍스트가 닫혔고 트랙이 종료됐으며 다시 녹음할 수 있었다. |
| D4 | PASS | 격리 포트 8889에서 정상 작업과 PDF를 조회했다. 손상 파일 16개 모두 해당 요청에 404를 반환했고 SHA-256가 유지됐다. |
| Z1 | PASS | 전체 pytest 450 통과, 16 건너뜀, 실패·설정 오류 0. Node `tests/*.mjs` 20개 모두 종료 코드 0. |

T1~T4에서 안 침과 더 침은 0이었다. 유일한 허용폭 밖 타격은 T3의 120%, 시드 37, 틱 82 닫힌 하이햇이었다. 주입 오차가 +18.789ms였고 해당 마디의 이론 허용폭은 18.750ms였다. 채점 결과는 늦음 19.8ms였다.

| S1의 60ms 주입 | 맞음 | 빠름 | 늦음 | 안 침 |
|---|---:|---:|---:|---:|
| 스네어 늦게 2,235음 | 0 | 60 (2.68%) | 1,432 (64.07%) | 743 (33.24%) |
| 킥 빠르게 2,955음 | 0 | 1,994 (67.48%) | 0 | 961 (32.52%) |

### 2차 실행 증거

| 명령 | 결과 |
|---|---|
| `python -m pytest -q tests/test_round_fix1.py tests/test_practice.py tests/test_practice_subtick.py tests/test_file_alignment.py tests/test_score_take.py tests/test_round09_practice.py tests/test_beat_check.py` | 238 통과. [2단계 결과](../../../var/qa/round-fix1/round2-stage2.xml) · [T3·T5·S1 측정](../../../var/qa/round-fix1/round2-metrics.json) |
| `python -m pytest -q tests/test_file_alignment.py tests/test_score_take.py tests/test_round_fix1.py -k "not test_round_fix1 or extra_cymbal_articulations"` | 38 통과. [3단계 결과](../../../var/qa/round-fix1/round2-stage3.log) |
| `python -m pytest -q -rs --tb=short -o junit_family=legacy --junitxml=var/qa/round-fix1/round2-final.xml` | 450 통과, 16 건너뜀. 2단계에서 기록한 게이트 수치와 최종 재실행의 수치가 일치했다. [전체 로그](../../../var/qa/round-fix1/round2-final-pytest.log) · [최종 시험별 결과](../../../var/qa/round-fix1/round2-final.xml) |
| `Get-ChildItem tests -Filter *.mjs`로 열거한 파일마다 `node <file>` | [Node 20개 결과](../../../var/qa/round-fix1/round2-node-summary.log) |
| `node var/qa/round-fix1/round2-browser.mjs` | [Chrome 전송값과 마이크 복구](../../../var/qa/round-fix1/round2-browser.json) |
| `node var/qa/round-fix1/round2-d4-server.mjs` | [격리 서버 기동과 파일 해시](../../../var/qa/round-fix1/round2-d4-server.json) |

최종 건너뜀 16개에는 위 1차의 13개와 아래 3개가 포함된다. 세 시험 모두 동일한 체크포인트 파일이 없어 건너뛰었다.

| 파일과 시험 | 없는 경로 |
|---|---|
| `test_round_t2_decode.py` `test_native_tokens_and_staggered_eos` | `var/models/adt-str/setting-tau-0.8/model.safetensors` |
| `test_round_t2_decode.py` `test_joint_sources_match_independent_decoding` | `var/models/adt-str/setting-tau-0.8/model.safetensors` |
| `test_round_t2_decode.py` `test_oom_retries_unconsumed_chunks_on_cpu` | `var/models/adt-str/setting-tau-0.8/model.safetensors` |

### 2차 커밋

- `6a3a4a6` 승인된 기준 정정 문서 원문
- `ea987aa` 마디별 실제 연주 빠르기로 구간 채점
- `623018f` 차이나·스플래시·라이드 벨 채점
- `36bf994` 녹음 시작 실패 시 화면과 오디오 복구
- `a3e6cc1` 로컬 모델 파일이 없을 때 디코드 시험 건너뜀

2차 실행은 지정된 Python과 설치된 Node·Chrome을 사용했다. 시작부터 `CUDA_VISIBLE_DEVICES=-1`, `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`을 적용했고 모델을 내려받지 않았다. 실제 드럼 녹음과 모델 또는 평가 자료가 필요한 시험은 확인하지 못했다. 사용자 결정이 필요한 항목은 없다. 사용 모델은 Codex의 GPT-6 계열이다.
