# ROUND-F3 결과

2026-11-18 · `feat/round-f3-phone` · 기준 `7b5fe41` · 지시서 `0c38e6f` · UI 구현 `c87a603`

| 게이트 | 판정 | 근거 |
|---|---|---|
| G1 | 가용 자산 통과 · 전체 미검증 | FFmpeg E2E 사전 제외. Python 173개 통과, 평가 자산 누락 3개. Node 10개 통과. PDF·채보 SHA-256 10/10 일치. F1·F2 브라우저 회귀 통과. |
| P1 | 통과 | 네 크기 모두 듣기 중 터치로 펼침·접기, 파일 연습 중 접기, 새로고침 후 양쪽 상태 복원을 확인했다. Windows WebKit에서도 준비 상태의 터치와 복원을 확인했다. |
| P2 | 통과 | 네 크기에서 듣기·파일 연습 중 상태 띠 48 px, 기본 재생 패널 56 px, 악보와의 겹침 0 px². 펼친 상태도 면적 기준 충족. |
| P3 | 통과 | ‘그대만 있다면’ 30마디에 재생 위치를 옮겼을 때 현재 마디를 포함해 아이폰 세로 8·가로 4, 아이패드 세로 14·가로 12마디가 완전히 보였다. |
| V1 | 통과 · 브라우저 자동 시험 | 네 크기 전후 PNG 8장. 변경 후 듣기·파일·펼침에서 44 CSS px 미만 터치 대상 0개, 문서·악보 영역의 가로 넘침 0 px, JS 예외 0건. |

## 화면별 실측

듣기 시작과 파일 연습 시작의 기본 패널 면적 비율은 같았다. 펼침 비율은 30마디에서 옵션을 연 뒤 측정했다. 스크린샷은 같은 곡의 같은 30마디 재생 중 촬영했다.

| 화면 | 기본 패널 악보 비율 전 → 후 | 펼침 후 악보 비율 | 파일 연습 시작 시 보이는 마디 | 듣기 30마디에서 보이는 마디 전 → 후 | 스크린샷 |
|---|---:|---:|---:|---:|---|
| 393×660 | 39.3% → 82.2% | 75.1% | 14 | 2 → 8 | [before](../../../var/qa/round-f3/before-393x660.png) / [after](../../../var/qa/round-f3/after-393x660.png) |
| 852×340 | 47.0% → 68.2% | 68.2% | 8 | 3 → 4 | [before](../../../var/qa/round-f3/before-852x340.png) / [after](../../../var/qa/round-f3/after-852x340.png) |
| 820×1100 | 68.7% → 89.5% | 85.2% | 20 | 9 → 14 | [before](../../../var/qa/round-f3/before-820x1100.png) / [after](../../../var/qa/round-f3/after-820x1100.png) |
| 1180×740 | 70.1% → 85.1% | 85.1% | 20 | 12 → 12 | [before](../../../var/qa/round-f3/before-1180x740.png) / [after](../../../var/qa/round-f3/after-1180x740.png) |

기준 화면은 지시서 커밋의 HTML·JS·CSS를 사용했다. 악보 스크롤 영역과 뷰포트의 교차 면적에서 상태 띠·패널과 겹치는 면적을 빼고 전체 뷰포트 면적으로 나눴다. 마디는 해당 마디의 터치 영역 전체가 악보 영역과 화면에 들어오고 상태 띠·패널에 가리지 않을 때만 셌다. [변경 전 측정값](../../../var/qa/round-f3/before.json) · [변경 후 측정값](../../../var/qa/round-f3/after.json)

## 접기와 악보 배치

기존 접기는 CSS 선택자에 포함된 일부 버튼만 숨겼다. 재생바와 설정 등은 남았고 가로 듣기 화면에서는 별도 CSS가 접기 버튼까지 숨겼다. 수정 후에는 토글이 옵션 영역 전체의 표시 상태를 바꾸며, 브라우저의 로컬 저장소에 선택을 기억한다. 최초 방문은 접힌 상태다.

연습 화면의 공통 제목줄·탭바를 악보 목록으로 돌아가는 버튼 하나로 바꿨다. 카운트·마디·간격 바늘·BPM과 재생 패널은 레이아웃 안에서 각각 높이를 차지한다. 기본 악보 배치는 세로 2마디, 가로 4마디이며 재생 위치가 보이는 영역을 벗어나면 악보 안에서 스크롤한다.

## 회귀와 자산

`python -m pytest -q --ignore=tests/test_e2e.py`와 `node --test tests/*_test.mjs`를 실행했다. 평가 매니페스트 3개에 기록된 고유 WAV·MIDI 해시 79개를 원본 var에서 읽기 전용으로 대조했다. 일치한 3개의 사본으로 격리 재시험한 뒤에도 다음 파일이 필요했다.

| 테스트 | 누락 자산 |
|---|---|
| test_frozen_reference_manifest_and_assets_agree | 7_pop-groove7_138_beat_4-4_16.midi |
| test_every_frozen_egmd_pitch_is_supported_and_matches_original_midi | 같은 E-GMD MIDI |
| test_frozen_band_fallback_has_eight_distinct_performances_and_fixed_gains | synthetic-02.wav |

PDF 4곡 재판독과 기존 채보 1건 재기보에서 생성한 events.json·score.musicxml을 F2 기준 산출물과 대조했다. 백엔드 변경은 없다. 기존 F1·F2 시험은 접힌 초기 화면에서 옵션을 열도록 진입 절차를 조정했다. 듣기 중 판정·온셋 0건, 파일 재생과 가상 마이크 판정기, 재생바 끌기, 일시정지·반복, 페달, 오디오 예약과 MIDI 다운로드를 확인했다.

## 검증 환경

Windows Playwright WebKit 27.2는 준비 화면에서 네 크기 모두 악보를 렌더하고 접기 상태를 복원했다. 이 빌드에서 AudioContext가 undefined여서 재생 중 P1~P3 및 V1은 헤드리스 Chrome 터치 에뮬레이션으로 측정했다. **실제 아이폰·아이패드 Safari는 미검증**이다. [WebKit 준비 화면 측정값](../../../var/qa/round-f3/ready.json)

재현 순서는 다음과 같다. 브라우저를 실행하는 Python에는 Playwright가 필요하고 서버 Python은 drumscribe 환경을 사용한다.

```powershell
$env:CUDA_VISIBLE_DEVICES='-1'
python -m scripts.round_f1_scores C:/Project/drumscribe/var var/qa/round-f3/api
python scripts/round_f3_browser.py before --chrome --server-python <drumscribe-python>
python scripts/round_f3_browser.py after --chrome --server-python <drumscribe-python>
python scripts/round_f3_browser.py ready --server-python <drumscribe-python>
```

검증 서버와 디버깅 포트 8810·8811·8832·8833·8842의 리스너 종료를 확인했다. 스크린샷·측정 원본·사용자 파일 파생물은 이 작업 폴더의 var에만 보관했다.
