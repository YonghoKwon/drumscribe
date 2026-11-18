# ROUND-F4 결과

브랜치 `feat/round-f4-loop-listen` · 기준 `743b786` · 지시서 `1347669` · 구현 `45abe67`

정지 상태에서 시작과 끝 마디를 차례로 누르면 악보에 구간이 표시된다. 재생 막대의 **반복 듣기**로 시작하고, **해제**로 선택을 지운다. 듣는 중 두 마디를 새로 고르거나 빠르기(50~120%, 5% 단위)를 바꾸면 다음 회부터 적용된다. 준비 마디는 첫 회에만 나오며 설정에서 매회로 바꿀 수 있다.

| 게이트 | 판정 | 실측 근거 |
|---|---|---|
| G1 | 가용 시험 통과 · 자산 누락 3개로 전체 미검증 | FFmpeg E2E 사전 제외. Python 174개 통과, Node 11개 통과. PDF 4곡·채보 1건에서 events.json과 score.musicxml SHA-256 10/10 일치. 가상 마이크 반복에서 무타격 후 69 BPM 유지, 통과 후 74 BPM, 준비 1마디 유지. |
| L1 | 통과 | 3회 계획에서 두 경계 오차 모두 0ms, 준비 마디 1·0·0. 각 회 3타씩 총 9타, 구간 밖·중복 타격 0. 카운트 포함 메트로놈 12회, 경계 중복 0. |
| L2 | 통과 | ‘그대만 있다면’ 33–34마디를 120%로 3회 재생. 75개 예약 타격에서 막대와의 차이 중앙값 0, 최대 절댓값 0.014630 (16분음표 단위, 기준 ≤ 0.05). |
| L3 | 통과 | 실제 DOM 터치로 4→2 역순, 2→2 한 마디, 해제와 토글을 확인했다. 2마디를 재생하는 중 3→4를 고르고 속도를 100%에서 120%로 바꿨다. 첫 회는 기존 구간을 유지했고 둘째 회는 새 시작 마디·속도·준비 0마디를 사용했다. |
| V1 | 통과 · 브라우저 자동 시험 | 네 크기에서 문서·악보의 가로 넘침 0px, 악보와 상·하단 조작부의 겹침 0px², 44 CSS px 미만 터치 대상 0개, JS 예외 0건. 실제 아이폰·아이패드 Safari는 미검증. |

## 측정 자료

Chrome은 반복 재생 중, Windows WebKit은 구간 선택 후 정지 화면에서 측정했다. 각 화면 크기는 Safari의 보이는 영역을 기준으로 했다.

| 크기 | 반복 재생 | 정지 화면 |
|---|---|---|
| 393×660 | [Chrome](../../../var/qa/round-f4/chrome-393x660.png) | [WebKit](../../../var/qa/round-f4/webkit-393x660.png) |
| 852×340 | [Chrome](../../../var/qa/round-f4/chrome-852x340.png) | [WebKit](../../../var/qa/round-f4/webkit-852x340.png) |
| 820×1100 | [Chrome](../../../var/qa/round-f4/chrome-820x1100.png) | [WebKit](../../../var/qa/round-f4/webkit-820x1100.png) |
| 1180×740 | [Chrome](../../../var/qa/round-f4/chrome-1180x740.png) | [WebKit](../../../var/qa/round-f4/webkit-1180x740.png) |

동기 측정은 AudioContext에 예약한 드럼 시작 시각과 화면에 그린 막대의 인접 두 샘플을 보간해 비교했다. 반복 경계도 포함하도록 회차에 따라 마디 길이를 더해 연속 좌표로 환산했다. 스피커의 물리 출력 지연은 미검증이다. [Chrome 측정값](../../../var/qa/round-f4/chrome.json) · [WebKit 측정값](../../../var/qa/round-f4/webkit.json)

## 기존 동작과 자산

- F1·F2·F3 Chrome 브라우저 회귀에서 MIDI 다운로드, 듣기·파일 재생, 페달, 가상 마이크 조작 잠금, 패널 펼침·접기와 악보 배치를 확인했다.
- 별도 마이크 반복 시험은 무음 WAV를 가상 마이크에 공급했다. 첫 회는 무타격, 두 번째 회는 판정기에 박자와 일치하는 타격 1개를 주입해 통과 기준 90%와 증가량 5 BPM을 검증했다. [회차 기록](../../../var/qa/round-f4/mic.json)
- PDF 4곡을 재판독하고 저장된 채보 1건을 재기보해 F2·F3 기준 산출물과 대조했다. [해시와 악보별 결과](../../../var/qa/round-f4/api/report.json)
- 평가 매니페스트 3개에 필요한 고유 SHA-256 79개를 원본 var의 WAV·MIDI와 대조했다. 3개가 일치했다. 일치 파일을 격리 경로에 복사해 재시험했으며 E-GMD의 `7_pop-groove7_138_beat_4-4_16.midi` 부재로 데이터셋·매핑 시험 2개, `synthetic-02.wav` 부재로 밴드 믹스 시험 1개가 FileNotFoundError를 반환했다. [자산 대조](../../../var/qa/round-f4/asset-inventory.json)

## 재현

PowerShell에서 drumscribe 환경 Python으로 실행한다. GPU를 끄고 브라우저용 Python 패키지와 WebKit 경로를 지정한다.

```powershell
$env:CUDA_VISIBLE_DEVICES='-1'
$env:PYTHONPATH=(Resolve-Path var/qa/round-f3/pw).Path
$env:PLAYWRIGHT_BROWSERS_PATH=(Resolve-Path var/qa/round-f3/browsers).Path
python -m pytest -q --ignore=tests/test_e2e.py --basetemp=var/qa/round-f4/pytest
node --test tests/*_test.mjs
python -m scripts.round_f1_scores C:/Project/drumscribe/var var/qa/round-f4/api
python -m scripts.round_f4_browser
```

검증에 사용한 8810·8811·8832·8833·8842 포트의 리스너 종료를 확인했다. 스크린샷·측정 원본·사용자 파일 파생물은 작업 폴더의 var에 보관했다.
