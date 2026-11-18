# ROUND-U1 앱 전체 UX/UI 검토 결과

기준 `a42706e` · 지시서 `19768e9` · 구현 및 검증 스크립트 `6038457c2108` · `feat/round-u1-ux`

아이폰 세로 크기에서 채보 악보와 조작부가 겹친 면적은 68,145 CSS px²에서 0으로 줄었다. 가로 852×340에서는 채보 악보의 129,444px²와 박자 격자의 45,600px²가 가려졌고, 수정 후 두 화면 모두 0이었다. 채보 결과를 열면 악보가 먼저 보이고, 재생과 파일 교체는 악보를 스크롤하면서 쓸 수 있다. 긴 곡명으로 연 채보 첫 화면에서 852×340 가로 화면에 완전히 보인 음표 머리는 0개에서 50개가 되었다.

| 게이트 | 판정 | 근거 |
|---|---|---|
| G1 | 가용 시험 통과 · 자산 누락 3개로 전체 미검증 | FFmpeg 의존 E2E 사전 제외. Python 181개 통과, 3개 자산 누락. Node 11개 통과. 산출물 SHA-256 10/10 일치. 기존 듣기·반복·스크롤 프로브 6종 7회 통과. |
| U1 | 통과 | 아래 문제 목록의 상·중 미해결 0건. |
| U2 | 통과 | 네 크기 × 두 테마 × 12개 화면 상태. 가로 넘침, 화면 옆으로 잘린 조작부, 측정한 핵심 영역 겹침, 44 CSS px 미만 터치 대상, JS 예외, 콘솔 오류 모두 0. |
| U3 | 통과 | WebKit 및 Chrome 흐름 7개 통과. 실제 CPU 채보와 PDF 판독, Chrome 가상 마이크 정밀 점검·연습 기록까지 확인. |
| V1 | 통과 | 전후 각각 108장. 주요 화면별 비교와 계측 원본은 아래 표에 연결했다. |

## 발견 사항과 조치

| 심각도 | 재현 조건과 문제 | 조치 및 재시험 | 비교 화면 |
|---|---|---|---|
| 상 | 채보 결과에서 고정 재생기·도구가 악보를 덮고, 첫 화면의 녹음 안내가 악보보다 먼저 나옴 | 악보를 먼저 배치하고 범례를 필요할 때 펼치도록 변경. 인쇄에는 범례를 포함. 재생기·탭과 스크롤 본문이 서로 다른 공간을 사용하도록 변경. 악보 다시 그리기·내려받기·인쇄는 본문에서 접근 | [전](../../../var/qa/round-u1/before-393-dark-first-result.png) · [후](../../../var/qa/round-u1/after-393-dark-first-result.png) · [전](../../../var/qa/round-u1/before-852-light-result.png) · [후](../../../var/qa/round-u1/after-852-light-result.png) |
| 상 | 짧은 가로 화면에서 박자 상태 카드와 하단 조작부가 격자를 덮음 | 본문만 스크롤하고 시작·종료 버튼은 별도 공간에 유지 | [전](../../../var/qa/round-u1/before-852-light-beat.png) · [후](../../../var/qa/round-u1/after-852-light-beat.png) |
| 상 | 채보 도중이나 결과에서 새로고침하면 처음 화면으로 돌아감. PDF에서는 대조하던 마디를 잃음 | 작업 ID와 마디를 주소에 보관. 재업로드 없이 진행 조회·악보·곡명 복원. 다른 파일을 누르면 초기화 | [전](../../../var/qa/round-u1/before-state-restore.png) · [후](../../../var/qa/round-u1/after-state-restore.png) · [전](../../../var/qa/round-u1/before-state-bar-restore.png) · [후](../../../var/qa/round-u1/after-state-bar-restore.png) |
| 중 | PDF 편집 칸 36×32px, 재생 칩 높이 34px, 탭·설정 필드 일부 40px. PDF 격자를 옆으로 밀면 악기 이름이 사라짐 | 탭·칩·숫자 조절·체크박스 라벨·질문 선택·편집 칸의 터치 범위 확대. 격자의 악기 이름 열 고정 | [전](../../../var/qa/round-u1/before-393-dark-editor.png) · [후](../../../var/qa/round-u1/after-393-dark-editor.png) · [전](../../../var/qa/round-u1/before-820-light-tools.png) · [후](../../../var/qa/round-u1/after-820-light-tools.png) · [전](../../../var/qa/round-u1/before-393-light-settings.png) · [후](../../../var/qa/round-u1/after-393-light-settings.png) |
| 중 | 연주 점검 밖의 화면이 어두운 모드에서도 밝았고, 연주 점검의 비활성 버튼은 활성 색상으로 보임 | 화면·시트·입력·오류 색상을 맞추고 악보지는 흰 바탕에 검은 기보 유지. 어두운 악보지 커서와 버튼 상태 대비 보완 | [전](../../../var/qa/round-u1/before-393-dark-home.png) · [후](../../../var/qa/round-u1/after-393-dark-home.png) · [전](../../../var/qa/round-u1/before-393-dark-library.png) · [후](../../../var/qa/round-u1/after-393-dark-library.png) · [전](../../../var/qa/round-u1/before-852-dark-live.png) · [후](../../../var/qa/round-u1/after-852-dark-live.png) |
| 중 | 가로 안전 영역을 좌우 59px, 하단 21px로 설정했을 때 박자 격자는 양옆 16px, 조작부는 아래 16px만 확보 | 본문·시트·조작부에 안전 영역 반영. 격자 양옆 59px, 조작부 왼쪽 59px·아래 29px 확인 | [전](../../../var/qa/round-u1/before-state-safe-area.png) · [후](../../../var/qa/round-u1/after-state-safe-area.png) |
| 중 | PDF와 연습 기록의 삭제를 누르는 즉시 항목이 없어짐 | 항목명을 포함한 삭제 확인. 취소 시 목록 보존, 열린 PDF 삭제 시 주소 정리 | [전](../../../var/qa/round-u1/before-state-cancel-delete.png) · [후](../../../var/qa/round-u1/after-state-cancel-delete.png) · [전](../../../var/qa/round-u1/before-state-cancel-record-delete.png) · [후](../../../var/qa/round-u1/after-state-cancel-record-delete.png) |
| 중 | 반복 설정은 다음 회부터 적용된다고 안내했으나 실제 재생은 새 시작 마디에서 바로 재개 | 안내를 재생 동작에 맞춤. PDF에서 넘어온 연주 점검의 뒤로 가기도 원래 대조 위치를 복원 | [전](../../../var/qa/round-u1/before-state-loop-help.png) · [후](../../../var/qa/round-u1/after-state-loop-help.png) · [전](../../../var/qa/round-u1/before-393-light-live.png) · [후](../../../var/qa/round-u1/after-393-light-live.png) |
| 중 | PDF 대기열과 실제 판독을 구별하기 어려웠고, 정밀 점검 중이라는 문구는 닫힌 연습 설정 안에 있었음 | 대기와 판독 상태를 구분. 정밀 점검 대기를 악보 위에 표시하고 완료 후 결과로 교체 | [전](../../../var/qa/round-u1/before-state-queue.png) · [후](../../../var/qa/round-u1/after-state-queue.png) · [전](../../../var/qa/round-u1/before-state-detail.png) · [후](../../../var/qa/round-u1/after-state-detail.png) |
| 중 | 들어 보기 시작 직후 입력이 가능한 마디를 눌러도 오디오 준비 중에는 이동이 무시됨. 일시정지 후 탐색 막대를 한 칸 앞으로 옮겨도 출력 준비 시간만큼 되감김 | 소리를 준비하는 동안 마디를 잠그고 진행 문구 표시. 일시정지한 오디오 시계를 기준으로 재예약. 오른쪽 한 칸 실측 전 11.24→11.20초, 수정 후 11.16→11.17초 | [전](../../../var/qa/round-u1/before-state-audio-start.png) · [후](../../../var/qa/round-u1/after-state-audio-start.png) · [전](../../../var/qa/round-u1/before-state-paused-seek.png) · [후](../../../var/qa/round-u1/after-state-paused-seek.png) |
| 중 | 마이크 거부 시 박자·연주 점검에서 브라우저의 영어 오류가 노출됨 | 마이크 허용과 녹음 파일 선택 경로를 한국어로 안내 | [전](../../../var/qa/round-u1/before-state-permission.png) · [후](../../../var/qa/round-u1/after-state-permission.png) |
| 하 | 빈 PDF 목록에 다음 행동 안내가 없고, 세로 화면의 파일 선택 아이콘에서 이름이 사라짐. 채보 용량 제한 안내가 중복됨 | 빈 목록에 PDF 선택 안내, 아이콘에 접근성 이름 추가. 중복 문구 제거. 브라우저 아이콘 요청의 404도 수정 | [전](../../../var/qa/round-u1/before-state-empty.png) · [후](../../../var/qa/round-u1/after-state-empty.png) · [전](../../../var/qa/round-u1/before-393-light-beat.png) · [후](../../../var/qa/round-u1/after-393-light-beat.png) · [전](../../../var/qa/round-u1/before-393-light-home.png) · [후](../../../var/qa/round-u1/after-393-light-home.png) |

## 화면별 계측

각 조합에서 채보 처음·결과 진입·악보·도구, PDF 목록·편집, 박자 기본·설정, 연주 기본·반복·펼침·설정을 열었다. before는 지시서 커밋의 프런트엔드를 격리 서버 응답에 적용했다. 다음은 같은 조건으로 캡처한 대표 쌍이다.

| 보이는 영역 | 밝은 모드 | 어두운 모드 |
|---|---|---|
| 393×660 | [전](../../../var/qa/round-u1/before-393-light-first-result.png) · [후](../../../var/qa/round-u1/after-393-light-first-result.png) | [전](../../../var/qa/round-u1/before-393-dark-editor.png) · [후](../../../var/qa/round-u1/after-393-dark-editor.png) |
| 852×340 | [전](../../../var/qa/round-u1/before-852-light-beat.png) · [후](../../../var/qa/round-u1/after-852-light-beat.png) | [전](../../../var/qa/round-u1/before-852-dark-expanded.png) · [후](../../../var/qa/round-u1/after-852-dark-expanded.png) |
| 820×1100 | [전](../../../var/qa/round-u1/before-820-light-tools.png) · [후](../../../var/qa/round-u1/after-820-light-tools.png) | [전](../../../var/qa/round-u1/before-820-dark-live-settings.png) · [후](../../../var/qa/round-u1/after-820-dark-live-settings.png) |
| 1180×740 | [전](../../../var/qa/round-u1/before-1180-light-library.png) · [후](../../../var/qa/round-u1/after-1180-light-library.png) | [전](../../../var/qa/round-u1/before-1180-dark-result.png) · [후](../../../var/qa/round-u1/after-1180-dark-result.png) |

문서 너비와 조작부 좌우 경계를 검사했다. PDF 편집 격자의 의도된 내부 가로 스크롤은 격자 안에서 확인했다. 크기는 실제 CSS 경계 상자로 측정했고, 체크박스는 연결된 라벨을 포함한 터치 범위를 썼다. 겹침은 업로더·채보 악보와 도구·PDF 목록과 격자·박자 격자와 해당 헤더·재생기·탭, 연주 악보와 상태 카드·도크 사이의 교차 면적으로 계산했다. 대화상자는 열림 애니메이션이 끝난 시점에 측정했다. 주요 본문·힌트·기본 버튼·선택 탭·격자 머리글 등 표본의 최소 텍스트 대비는 5.12:1이었다. [수정 전 계측](../../../var/qa/round-u1/before.json) · [수정 후 계측](../../../var/qa/round-u1/after.json) · [Chrome 안전 영역](../../../var/qa/round-u1/after-safe-area.json)

## 실사용 흐름과 회귀

- **채보** — 10초 WAV를 WebKit·Chrome에서 각각 업로드하고, 진행 중 새로고침한 뒤 실제 CPU 모델 결과를 열었다. Chrome에서 가상 마이크 녹음 종료·파일 교체, 재생·일시정지·0.75× 속도, MIDI 내려받기와 인쇄 버튼 호출을 확인했다. WebKit에서 MusicXML 내려받기와 인쇄용 화면을 확인했다. Chrome 인쇄 레이아웃은 PDF 1쪽으로 출력했다. OS 인쇄 대화상자와 물리 출력은 미검증이다. [작업 중](../../../var/qa/round-u1/flow-working.png) · [인쇄 화면](../../../var/qa/round-u1/flow-webkit-print.png)
- **악보** — 글자 기반 PDF, 윤곽 PDF, 래스터 전용 스캔 PDF를 생성해 실제 가져오기 API로 판독했다. 실제 PDF의 해석 질문에서 답을 바꿔 확정했다. 원본 캔버스·약자 표시, 확인 필요 마디 탐색, 마디 이동·새로고침, 확정·연습·뒤로 가기를 검증했다. [글자](../../../var/qa/round-u1/flow-pdf-text.png) · [윤곽](../../../var/qa/round-u1/flow-pdf-outline.png) · [스캔](../../../var/qa/round-u1/flow-pdf-scan.png) · [해석 질문을 확정한 악보](../../../var/qa/round-u1/flow-pdf-시작.png)
- **연주 점검** — 기준 악보 선택·복원, 들어 보기·일시정지·탐색, 마디 터치·반복·빠르기·초기화, 가상 마이크 연주와 정밀 결과·기록까지 Chrome으로 확인했다. WebKit에서 2~3마디를 선택한 뒤 세로에서 가로로 회전해 선택 유지와 도크 접기를 확인했다. [반복 듣기](../../../var/qa/round-u1/flow-loop.png) · [정밀 결과](../../../var/qa/round-u1/flow-practice-result.png)
- **박자와 공통 동작** — 수동 BPM, 탭 템포 4회, 가상 마이크 시작·종료, 결과·기록을 확인했다. 탭 이동과 브라우저 뒤로 가기, 긴 파일명, 파일 미선택 오류도 시험했다. 권한 거부는 브라우저의 마이크 요청을 NotAllowedError로 거부해 재현했다. 빈 목록·삭제 취소·대기 상태의 전후 비교에는 격리된 고정 응답을 사용했다. [박자 결과](../../../var/qa/round-u1/flow-beat-result.png) · [마이크 거부](../../../var/qa/round-u1/flow-denied-liveMic.png)
- **G1** — FFmpeg 전용 `tests/test_e2e.py`를 사전에 제외했다. 고정 매니페스트의 음원·MIDI 해시 79개를 원본 var에서 찾은 결과 3개가 일치했다. 일치 파일을 격리 폴더에 복사해 재시험했다. E-GMD의 `7_pop-groove7_138_beat_4-4_16.midi` 부재로 데이터셋·매핑 시험 2개, `synthetic-02.wav` 부재로 밴드 시험 1개가 FileNotFoundError를 반환했다. [자산 대조](../../../var/qa/round-u1/asset-inventory.json) · [자산 재시험](../../../var/qa/round-u1/assets.log) · [Python](../../../var/qa/round-u1/pytest-final.log) · [Node](../../../var/qa/round-u1/node-final.log)
- **판독과 듣기** — 실제 PDF 4곡을 다시 판독하고 저장된 채보 1건을 다시 기보했다. 각각의 events.json과 score.musicxml이 전후 동일했다. 그대만 있다면 33~34마디 3회, 예약 타격 75개와 커서의 오차 중앙값 0, 최대 절댓값 0.022594 (16분음표 단위, 기준 ≤0.05). 프로브의 접속 포트와 스크린샷 출력 위치만 격리 경로로 바꾸고 Chrome의 GPU를 껐다. [기준 해시](../../../var/qa/round-u1/api/report.json) · [수정 후 해시](../../../var/qa/round-u1/hash-after/report.json) · [동기 측정](../../../var/qa/round-u1/listen_sync-loop.log) · [마디 선택 스크롤](../../../var/qa/round-u1/loop_scroll.log) · [재생 중 스크롤](../../../var/qa/round-u1/scroll_while_playing.log)

## 재현과 남은 검증

작업 폴더의 drumscribe Python 환경에서 `CUDA_VISIBLE_DEVICES=-1`, `PYTHONUTF8=1`, `PYTHONPATH=var/qa/round-f3/pw`, `PLAYWRIGHT_BROWSERS_PATH=var/qa/round-f3/browsers`를 사용했다. Windows Chrome과 Playwright WebKit을 사용했고, CPU 채보용 체크포인트와 소스는 원본 var에서 작업 폴더 var로 복사했다.

```powershell
python -m scripts.round_f1_scores C:/Project/drumscribe/var var/qa/round-u1/api
Copy-Item C:/Project/drumscribe/var/jobs/1daa06e177934b20846f70270ebf8896/decoded.wav var/qa/round-u1/api/jobs/1daa06e177934b20846f70270ebf8896/
python scripts/isolated_server.py --port 8839 --job-root var/qa/round-u1/api
```

같은 환경을 지정한 별도 터미널에서 다음 순서로 실행한다.

```powershell
python -m scripts.round_u1_browser before
python -m scripts.round_u1_browser after
foreach ($flow in 'pdf','webkit_navigation','webkit_transcribe','transcribe','practice','beat','denied') { python -m scripts.round_u1_flows $flow }
python -m scripts.round_u1_probes
```

실제 아이폰 15 프로·아이패드 에어 4세대 Safari, 실제 마이크와 스피커는 **미검증**이다. 브라우저 가상 입력과 안전 영역 모의값을 기기 실측과 구분했다. 스크린샷·음원·PDF·판독 파생물은 이 작업 폴더의 var에만 보관했다. 2026-11-18 18:59 KST에 검증 포트 8839의 리스너 종료를 확인했다.
