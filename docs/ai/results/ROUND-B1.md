# ROUND-B1 결과: 박자 점검 다시 만들기

브랜치 `feat/round-b1-tempo`. 모델: 구현 Sonnet 5.6(중간), 계획·검수 Opus 5.6(중간).
엔진은 태그 `round-b1-engine-freeze-2`(dada713)에서 고정했다. **엔진 확인 게이트 가운데 T6, C1, C2, C3, R1, R2, C5는 미달이다.** 머지 여부는 사용자가 정한다.

## 1. 엔진 확인 (101종, Claude가 1회 실행, ADD-C의 수치)

| 게이트 | 판정 | 수치 |
|---|---|---|
| T1 | PASS | 98.0% |
| T2 | PASS | 배수까지 85.1%, 바로잡으면 96.0% |
| T3 | PASS | 중앙값 0.41%, p95 1.46% |
| T4 | PASS | 100% 찾음, 잘못 짚은 곳 3분당 0.30 |
| T5 | PASS | 기준 안 |
| T6 | **FAIL** | 258/303 |
| T7 | PASS | 기준 안 |
| R1 | **FAIL** | p95(BPM): 목표 그대로 2.40, 0.75배 3.00, 1.3배 3.60, 목표 없음 90.2, 템포 변화 4.20 |
| R2 | **FAIL** | 잘못 뜬 말 3.6%(기준 안), 8박 안 알림 91/101 |
| C1 | **FAIL** | 83.0% |
| C2 | **FAIL** | 353/379 |
| C3 | **FAIL** | 100/101 |
| C5 | **FAIL** | 세는 동안 말 20회(한 연주) |
| P1 | PASS | 2.1초 |

명령: `python scripts/round_b1_eval.py confirm2`(Claude만). 2단계에서는 다시 돌리지 않았다.

### 개발용 66종 (`var/qa/round-b1/dev2.json`, `python scripts/round_b1_eval.py dev2`)

T1 98.5% PASS, T2 92.4%/97.0% PASS, T3 0.44%/2.21% PASS, T4 99.2%·0.37 PASS, T5 PASS(5ms 3.1, 10ms 6.2, 20ms 12.6, 30ms 14.3), T6 184/198 FAIL, T7 PASS, R1 FAIL(p95 목표 그대로 3.80, 0.75배 2.70, 1.3배 4.20, 없음 29.40, 변화 6.18), R2 FAIL(잘못 뜬 말 6.5%, 59/66), C1 88.2% FAIL, C2 237/247 FAIL, C3 66/66 PASS, C5 FAIL(세는 동안 0회, 들어간 뒤 p95 4.30, 잘못 뜬 말 6.7%), P1 1.9초 PASS.

## 2. 2단계 게이트 (화면·악보·API)

| 게이트 | 판정 | 수치 |
|---|---|---|
| G1 | PASS(기존 실패 7개 제외) | pytest 248 통과, 1 건너뜀, 7 실패. 실패 7개는 이 worktree에 데이터 파일이 없어서이며 작업 전과 같다(`test_dataset` 2, `test_e2e` 4, `test_mapping` 1). Node 19/19 통과 |
| S1 | PASS | 전체·중간 시작·중간 종료·박자표 변화·빠르기 변화 각 2개에서 첫·끝 마디와 마디 시작 시각(±80ms)이 모두 맞음. 다른 곡 악보 3개, 반복 마디 구간 1개는 거절 |
| C4 | PASS | 악보 첫 마디 하이햇 4번은 연주, 그 앞 2번만 센 것으로 봄 |
| U1 | PASS | 393×852, 852×393, 1180×820에서 준비·설정·실시간(대기/연주)·녹음·분석 중·결과(악보 있음/없음)·실패(짧음/오류)·기록 11화면씩. 가로 넘침 0, 가려진 단추 0, 44px 미만 0, JS 예외 0. 실시간 숫자 높이 132px(393×852), 109px(852×393), 155px(1180×820) |
| P1 | PASS | 4분 합성 녹음: 악보 없이 1.9초, 100마디 악보와 함께 3.1초(CPU, `beat_check.analyse`) |

S1·C4는 여기서 합성한 악보와 연주로만 확인했다(`tests/test_score_take.py`). 추가로 무작위 구간 240번(빠진 타 0~5%, 더 친 타 0~5%, 흔들림 4~15ms)을 타격 목록 수준에서 돌려 마디 번호를 틀리게 말한 경우는 0번이었다. 자신 있다고 한 비율은 마디가 다 다른 악보 79/80, 4마디 구절이 반복되는 악보 69/80, 다른 곡 0/80이다.

### 확인 명령

```
python -m pytest -q
for f in tests/*.mjs; do node $f; done
python scripts/round_b1_fixture.py
node scripts/round_b1_browser.mjs 393    # 852, 1180, flows 도 같은 방식, 4개까지 동시
```

화면 사진: `var/qa/round-b1/screens/`. 브라우저 시험은 자체 서버(8801~8804)와 `var/qa/round-b1/server-*`의 job root·practice-log를 쓰고, 합성 파일을 가짜 마이크로 넣는다. `flows`는 세기 바꾸기, ÷2/×2, 목표 근처 다시 분석, 흔들린 곳·그림에서 듣기, 실패 뒤 다시 분석(각 크기 실행에 포함), 마이크 끊김, 화면 가려짐, wakeLock 없음, 기록 다시 보기, 연주 점검 화면의 기록 표시를 확인한다.

## 3. 만든 것

- `frontend/beat.{html,js,css}` 새로 씀, `frontend/beat-report.mjs`(DOM 없는 계산).
- `backend/app/practice/score_take.py`: 검출한 타격(킥/스네어/심벌)을 악보의 빠르기 지도에 맞춰 어느 위치부터든 찾는다. 다른 위치가 비슷하게 설명하면 마디 번호를 말하지 않는다. `compare.py`는 4/4·고정 빠르기 전제라 계열 표만 쓰고, 곡 전체를 친 경우에는 `file_alignment.align`과 마디선이 어긋나면 거절한다. 두 파일은 바꾸지 않았다.
- `backend/app/practice/beat_check.py`, `beat_routes.py`: `POST /api/beat-check`, `GET /api/beat-check/{id}`.
- `practice/log.py`: 새 요약 항목을 함께 받는다. 연주 점검의 기존 형식은 그대로다.
- 엔진에 더한 입력: `tempo.analyze(..., near_target)`, `TempoFollower.setFactor`. 기존 입력의 결과가 태그와 같음을 `tests/test_tempo_unchanged.py`, `tests/tempo_unchanged_test.mjs`로 확인한다. `live-engine.mjs`와 판정 상수·알고리즘은 바꾸지 않았다.
- `live-engine.mjs`(1단계에서 바뀜)와 이를 쓰는 파일의 import에 `?v=round-b1`을 붙였다. `live.js`는 import 문자열만 바뀌었다.

## 4. 바꾼 시험

기존 `tests/` 시험은 고치지 않았다. 새 시험: `test_score_take.py`, `test_beat_check.py`, `test_tempo_unchanged.py`, `beat_report_test.mjs`, `tempo_unchanged_test.mjs`. `scripts/round_k1_cdp.mjs`에는 Chrome 추가 인자와 오류에 명령 이름을 더했다.

예전 박자 점검 화면을 조작하는 과거 확인 스크립트(`round09_browser/latency`, `round10_browser/latency/calibration_ui`, `round_f1_browser`, `round_u1_browser/flows`의 박자 점검 부분)는 이제 맞지 않는다. 고치지 않았다.

## 5. 못 한 것과 한계

- 실제 iPhone·iPad Safari, 실제 드럼과 마이크로는 확인하지 않았다. 헤드리스 Chrome과 합성 소리만 썼다.
- 악보 맞추기는 합성 소리로만 확인했다. 실제 드럼은 킥·스네어 구별이 더 거칠어 `맞추지 못해`가 자주 나올 수 있다. 같은 마디가 반복되는 곡이나 구간은 일부러 거절한다.
- 실시간 엔진의 오독이 화면에서도 보였다. 브라우저 시험용 합성 연주(목표 100, 일정)를 재생하면 6.9~9.9초에 133.4(4/3배)를 읽고 `많이 빨라요`를 띄운 뒤 `빠르기를 재는 중`을 거쳐 100으로 돌아온다. 분석 결과는 맞다. 엔진 고정 조건이라 고치지 않았다(R1·R2 미달과 같은 종류).
- 실시간은 목표 BPM 하나와 비교한다. 악보의 빠르기 변화는 결과 분석에서만 반영한다.
- 스피커로 클릭을 켜면 분석 녹음에 클릭이 섞인다. 설정에 헤드폰을 쓰라고 적었다.
- 예전 결과의 `클릭 끊김 구간 맞음` 표시는 없어졌다(끊기 훈련 자체는 남아 있다).
- 녹음은 10분(서버 디코딩 한도)에서 끝내고 분석한다.
- 페달의 `이전/다음 마디`는 박자 점검에서 하는 일이 없어 선택 칸을 숨겼다.
