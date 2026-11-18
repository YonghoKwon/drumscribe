# ROUND-F2 결과

2026-11-18 KST · `feat/round-f2-practice-ui` · 기준 `b053010` · 지시서 `3d5271f` · 구현 `1135715`

| 게이트 | 판정 | 근거 |
|---|---|---|
| G1 | 가용 자산 통과 · 전체 미검증 | FFmpeg E2E를 수집 전에 제외했다. 기존 Python 173개 통과, 자산 누락 실패 3개. Node 10개 통과. PDF 4곡과 채보 1건의 해시 10/10 일치. 기존 F1 브라우저 2개 크기에서 듣기 중 판정·온셋 0건. |
| A1 | 통과 | 어쿠스틱 14종의 출력·감쇠, 음색 차이, 하이햇 차단을 확인했다. 템포 변화·서브틱을 포함한 Web Audio 버퍼 시작 예약의 최대 오차 0 ms. |
| U1 | 통과 | 듣기·파일의 위치 이동, 일시정지·재개와 반복 2회차, 실제 포인터로 파일 재생바 끌기, 시작 마디 강조·듣기 중 이동·두 번째 탭과 길게 눌러 반복 끝 지정, 가상 마이크 점검 중 마디 잠금 통과. |
| V1 | 통과 · 헤드리스 Chrome | 네 화면에서 준비·듣기 중 가로 넘침 0 px, 측정한 터치 대상 44 CSS px 미만 0개, JS 예외 0건. 네 화면에서 안전 영역 여백 적용 확인. |

## 악보와 조작부

악보를 누르면 해당 마디가 강조된다. 정지 상태에서 이후 마디를 한 번 더 누르면 반복 끝으로 정한다. 듣기 중에는 탭으로 이동하고 길게 눌러 반복 끝을 정한다. 재생바에는 현재·전체 시간, 마디와 반복 구간이 표시된다. 파일 재생 중 위치를 옮기면 그 지점부터 실시간 판정을 새로 시작한다. 마이크 점검 중에는 재생바를 숨기고 마디 선택을 잠근다.

가로 화면에서 악보 목록을 탐색 막대 옆에 두고, 악보 영역 안에서 현재 줄로 자동 스크롤한다. 하단 조작부를 접을 수 있고 설정 시트에서 악보 크기와 소리 종류를 선택할 수 있다.

## 같은 악보의 전후 비교

‘그대만 있다면’의 첫 화면에서 조작부에 가리지 않은 악보 영역의 넓이를 전체 뷰포트 넓이로 나눴다. 듣기 중 측정은 준비 마디 0, 재생바가 열린 상태다. 아래 파일들은 이 작업 폴더의 `var/qa/round-f2/`에 있다.

| 화면 (CSS px) | 준비 상태 변경 전 → 후 | 변경 후 듣기 중 | 스크린샷 (변경 전 / 후 / 듣기 중) |
|---|---:|---:|---|
| 1180x820 | 46.4% → 76.8% | 72.9% | [before-1180x820.png](../../../var/qa/round-f2/before-1180x820.png) / [after-1180x820.png](../../../var/qa/round-f2/after-1180x820.png) / [playing-1180x820.png](../../../var/qa/round-f2/playing-1180x820.png) |
| 820x1180 | 62.5% → 77.1% | 70.7% | [before-820x1180.png](../../../var/qa/round-f2/before-820x1180.png) / [after-820x1180.png](../../../var/qa/round-f2/after-820x1180.png) / [playing-820x1180.png](../../../var/qa/round-f2/playing-820x1180.png) |
| 852x393 | 0.0% → 54.9% | 53.9% | [before-852x393.png](../../../var/qa/round-f2/before-852x393.png) / [after-852x393.png](../../../var/qa/round-f2/after-852x393.png) / [playing-852x393.png](../../../var/qa/round-f2/playing-852x393.png) |
| 393x852 | 26.1% → 60.7% | 52.1% | [before-393x852.png](../../../var/qa/round-f2/before-393x852.png) / [after-393x852.png](../../../var/qa/round-f2/after-393x852.png) / [playing-393x852.png](../../../var/qa/round-f2/playing-393x852.png) |

Chrome CDP로 상단 12, 좌우 32, 하단 18 CSS px의 안전 영역을 주입했다. 네 화면에서 하단 막대와 화면 가장자리 사이의 실측 거리는 좌우 32, 하단 18 px였다. 설정 시트의 컨트롤과 연결된 레이블, 악보 줌·다크 모드 전환도 점검했다. iPad Air 4세대와 iPhone 15 Pro의 실제 Safari, 주소창 변화, 무음 스위치, 실물 마이크·스피커 음질은 **미검증**이다.

## 음원 합성과 계측

외부 샘플 없이 킥의 피치 감쇠·클릭, 스네어의 바디·와이어, 탐의 여러 공명 모드, 하이햇·심벌의 금속성 성분을 합성한다. 악보에 쓰이는 악기의 세기 3단계를 OfflineAudioContext로 미리 렌더하고 타격마다 재생 속도를 조금씩 바꾼다. 짧은 생성 임펄스 응답과 컴프레서·리미터를 거쳐 출력한다. 단순 모드는 기존 합성기를 사용한다. iOS용으로 사용자 동작에서 오디오 컨텍스트를 재개하고 지원되는 환경에서는 재생·녹음 오디오 세션을 선택한다.

표의 잔음 길이는 정규화 진폭 0.002를 마지막으로 넘은 시점이다. 고역 지표는 연속 샘플 차의 제곱합을 신호 에너지로 나눈 값이다. 기준 샘플레이트는 44.1 kHz다.

| 악기 | 정규화 피크 | 잔음 (ms) | 고역 지표 |
|---|---:|---:|---:|
| kick | 0.731 | 221 | 0.00054 |
| snare | 0.748 | 143 | 0.27471 |
| side_stick | 0.530 | 56 | 0.04032 |
| high_tom | 0.670 | 185 | 0.00143 |
| mid_tom | 0.744 | 229 | 0.00079 |
| floor_tom | 0.748 | 299 | 0.00037 |
| closed_hat | 0.493 | 52 | 1.99287 |
| pedal_hat | 0.552 | 81 | 1.83476 |
| open_hat | 0.647 | 326 | 1.92815 |
| ride | 0.705 | 543 | 1.25421 |
| ride_bell | 0.600 | 308 | 0.04371 |
| crash | 0.675 | 739 | 1.13185 |
| china | 0.711 | 456 | 1.09357 |
| splash | 0.669 | 269 | 1.29875 |

고스트·악센트 스네어의 RMS와 고역 지표 순서, 오픈 하이햇을 닫았을 때 잔음 감소를 별도로 확인했다. 예약 오차는 악보의 기대 시각과 Web Audio 소스의 start 인자를 대조한 값이다. 기기 출력 지연과 주관적인 음질은 이 시험의 측정값에 포함되지 않는다.

## G1 회귀와 자산

기준 커밋의 백엔드를 이 작업 폴더의 `var/qa/round-f2/base/`에 추출했다. TalkFile 3곡, MS3 1곡을 재판독하고 기존 채보 원시 데이터 1건을 다시 기보했다. 기준과 변경 버전에서 생성한 다섯 쌍의 `events.json` 및 `score.musicxml` SHA-256을 직접 대조했다. 증거는 `base/var/api/report.json`과 `api/report.json`에 있다.

`C:/Project/drumscribe/var`를 읽기 전용으로 검색했다. 두 평가 매니페스트의 고유 WAV·MIDI 해시 48개 중 WAV 2개를 찾아 이 작업 폴더의 격리 자산 디렉터리에 복사해 재시험했다. 다음은 실제 파일 누락 실패다.

| 테스트 | 확인한 누락 자산 |
|---|---|
| test_frozen_reference_manifest_and_assets_agree | E-GMD 원본 7_pop-groove7_138_beat_4-4_16.midi |
| test_every_frozen_egmd_pitch_is_supported_and_matches_original_midi | 같은 E-GMD MIDI |
| test_frozen_band_fallback_has_eight_distinct_performances_and_fixed_gains | synthetic-02.wav |

기존 F1 브라우저 시험에서 두 화면 모두 듣기 전용 판정기 없음, 듣기 예약 오차 0 ms, 페달·헤드폰 모니터 및 MIDI 내려받기를 확인했다.

## 재현과 종료

drumscribe Python 환경에서 CPU 전용으로 실행했다. 기준 화면은 지시서 커밋에서 같은 브라우저 측정기의 before 모드로 캡처했다.

```powershell
$env:CUDA_VISIBLE_DEVICES='-1'
python -m pytest -q --ignore=tests/test_e2e.py --basetemp=var/qa/round-f2/pytest
node --test tests/*_test.mjs
python -m scripts.round_f1_scores C:/Project/drumscribe/var var/qa/round-f2/api
python -m scripts.round_f2_browser after
```

측정 원본은 `var/qa/round-f2/{before,after,audio}.json`에 있다. 검증에 사용한 서버·디버깅 포트 8810, 8811, 8832, 8833의 리스너가 모두 종료된 것을 확인했다.
