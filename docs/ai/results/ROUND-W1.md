# ROUND-W1 결과: 공개용 웹 버전 (GitHub Pages)

구현과 시험: Opus 5.6 medium. 2026-12-26, Windows 11, Chrome headless(CDP). 게시는 하지 않았다.

## 1. 판정

| 항목 | 판정 | 근거 |
|---|---|---|
| W1 PC와 같은 결과 | PASS | 녹음 15개(합성 8, E-GMD 5, 실제 연주 2)로 요청 29건을 비교해 29건 같음, 숫자 최대 차이 0. 벡터 PDF 9개(합성 7, 개인 악보 2)의 타격, 표기, 확인할 마디, MusicXML이 모두 같음. 윤곽선 PDF 4개(합성 3, Print to PDF 개인 악보 1)도 같음. 개인 악보는 3쪽 58마디에 91.7초(PC 앱은 시제품 때 58초)였고, 읽는 중 취소한 뒤 다른 PDF를 읽었다. |
| W2 PC 앱 그대로 | PASS | `detect`·`attacks` 전후 비교 27개 파일 6,855타 차이 0. `beat_check.analyse` 23건 출력 파일이 바이트까지 같음. pytest 567건 통과·26건 건너뜀(새 시험 6건 포함), Node 22개 통과. 단, 전체 pytest 5번 가운데 1번은 1건이 실패했고 원인을 찾지 못했다(5절). 박자 점검 화면 시험(screens a~d, flows, moment, score, records, keep, rest, mic, swipe, live-same, b1 5종) 모두 통과. |
| W3 하위 경로에서 전 기능 | PASS | `/drumscribe/`에서 실시간, 연습, 파일(WAV·MP3), 악보, ÷2/×2, 시작 마디, 녹음 저장, 탭 템포, 메트로놈, 지연 보정 시작과 실패 안내까지. 다른 사이트 요청 0, 404 0, 예외 0. 다른 경로(`/pages/`)와 압축 없는 서버에서도 분석된다. |
| W4 남는 것 없음 | PASS | 사용 뒤 localStorage에는 `drumscribe.beat.mode`만 있었다. sessionStorage, 쿠키, IndexedDB, Cache, 서비스 워커, OPFS는 비었다. |
| W5 크기·시간·메모리 | PASS | 아래 2절. 195초 370MB(기준 400), 597초 642MB(기준 1,000). |
| W6 실패 안내 | PASS | 받는 중 서버 끊김, 메모리 거절, 워커 종료(쉴 때·일하는 중), 잠긴 PDF 2종, 스캔, 빈 PDF, 글자만 있는 PDF, 깨진 PDF, PDF 아닌 파일, 소리 아닌 파일, 4초 녹음, 11분 파일, WebAssembly 없는 브라우저. 모두 이유가 나왔다. 브라우저 미지원을 뺀 나머지는 그 뒤에 다시 분석하거나 읽는 것까지 봤다. |
| W7 화면 | PASS | 7개 크기, 밝은·어두운 화면, 상태 19개, 734장면에서 넘침, 가림, 44px 미만, 14px 미만, 예외 0. |
| W8 넣은 것 | PASS | 배포 폴더와 커밋할 파일에서 로컬 경로, 접속 주소, 사용자 이름, 열쇠를 찾아 0. 음원, PDF, 글꼴 파일 0. 라이선스 원문은 `licenses.html`, 목록은 `docs/licenses.md`. |

## 2. W5 수치

압축 전송 기준이며, 이 PC의 Chrome에서 로컬 서버로 쟀다.

| | 도구 준비까지 | 받은 크기 |
|---|---|---|
| 첫 방문, 로컬 | 6.4초 | 20.8MB |
| 첫 방문, 10Mbit/s | 23.2초 | 20.8MB |
| 두 번째 방문 | 5.6초 | 0 |
| 캐시 기한이 지난 뒤, 10Mbit/s | 6.6초 | 0.1MB 미만(바뀐 것이 있는지만 확인) |

화면은 0.6초 안에 쓸 수 있고 그동안 녹음이 된다. PDF를 처음 넣을 때 7.0MB, 악보를 그릴 때 그리기 도구를 더 받는다.

| 녹음 | 분석 | 파일을 고르고 결과까지 | 워커 메모리 | 탭 전체 최대 |
|---|---|---|---|---|
| 195초 | 2.3초 | 2.6초 | 370MB (파이썬 257 + JS 54 + 파일 60) | 666MB |
| 597초 | 7.1초 | 7.6초 | 642MB (파이썬 553 + JS 30 + 파일 60) | 889MB |

파이썬 메모리는 줄어들지 않으므로 끝난 뒤 값이 최대값이다. JS와 파일은 분석 직후 값이다. 컴파일한 WebAssembly 코드는 워커 값에 없고 "탭 전체"에 들어 있다. 시제품은 195초에서 510MB, 598초에서 1,304MB였다.

## 3. 구조

- `web/build.py`가 `frontend/`, `backend/app`, `web/`을 모아 `var/pages`를 만든다. 화면과 분석 코드는 복사본을 두지 않는다. PC와 웹이 다른 곳은 `frontend/edition.mjs` 하나이고, 빌드가 `web/edition.mjs`로 바꿔 넣는다.
- 공용 코드에서 바꾼 것: 분석 본체를 `practice/take.py`로 옮겼고, `tempo.py`·`file_alignment.py`는 나눠 계산해 메모리를 줄였다. `importer.py`는 쪽마다 진행을 알리고 "음표 없음"을 따로 구분한다. `beat-score.mjs`의 마디 누름 영역은 다음 줄과 겹치던 아래쪽을 잘랐다. 겹친 곳은 전에도 다음 줄이 눌렸다.
- 워커는 blob 주소로 시작해 페이지의 CSP를 물려받는다. GitHub Pages는 워커용 헤더를 보낼 수 없기 때문이다. 막히면 파일 주소로 다시 시작하고, 이때는 워커 안의 `fetch`가 다른 사이트를 거절한다.

## 4. 지시에 없던 판단

- 악보 읽기와 분석은 워커를 나눴다. 분석을 시작하면 악보 워커를 쉬게 해 메모리를 돌려받는다. 악보를 읽는 중이면 둘이 함께 돈다.
- 악보를 녹음한 뒤에 넣어도 된다. 준비 화면의 `다시 분석`은 지금 고른 악보와 목표 BPM으로 분석한다.
- 44.1kHz WAV는 직접 읽는다. Chrome의 디코더는 16비트 값을 조금 다르게 바꿔 요청 3건에서 끝자리가 0.01 달랐다. 다른 형식과 샘플레이트는 브라우저가 읽으므로 PC의 FFmpeg와 끝자리가 다를 수 있다.
- 분석은 10분, 파일은 128MB, PDF는 20MB까지다.
- 60초 동안 아무것도 오지 않으면 받기 실패로 본다.
- 방문 통계 도구는 없지만 GitHub의 접속 기록은 남을 수 있다고 안내에 적었다.

## 5. 한계와 확인하지 못한 것

- **실제 아이폰·아이패드 Safari, Firefox, 안드로이드에서 열어 보지 않았다.** 폰에서는 시간이 더 걸리고 탭이 메모리 한도에 걸릴 수 있다. 시스템이 탭을 통째로 닫으면 녹음도 사라진다.
- 최소 버전 안내(Safari 16.4, Chrome 112, Firefox 114)는 문서 기준이다. [Pyodide 사용 안내](https://pyodide.org/en/stable/usage/index.html)가 Chrome 112, Firefox 112, Safari 16.4이고, [MDN 호환성 자료](https://github.com/mdn/browser-compat-data/blob/main/api/Worker.json)에서 모듈 워커가 Firefox 114부터다.
- GitHub Pages에 올린 상태, GitHub Actions 실행, Pages가 `.wasm`을 압축해 보내는지는 확인하지 못했다. 압축하지 않으면 받는 크기가 늘어난다.
- 열람 암호 없이 편집만 막은 AES PDF는 PC 앱에서 읽히지만 웹에서는 잠긴 PDF로 안내한다. RC4는 읽는다.
- 인터넷이 끊긴 채 10분이 넘으면 마이크를 새로 켜지 못할 수 있다. 녹음 모듈의 브라우저 캐시 기한 때문이다.
- 메모리 부족과 일하는 중 워커 종료는 워커에 스위치를 단 사본으로 일부러 냈다.
- 지연 보정이 성공하는 경우는 웹 버전에서 보지 못했다. 가짜 마이크에는 스피커 소리가 들어오지 않는다.
- 마지막 코드로 전체 pytest를 5번 돌렸는데 첫 번째에서 1건이 실패했다. 출력을 남기지 않아 어느 시험인지 모른다. 그 1건만 바로 다시 돌리니 통과했고, 전체 4번(3번은 동시에)과 서버·녹음·웹 시험 105건을 24번 더 돌려 다시 나오지 않았다. 이번 변경과 무관하다고 확인한 것은 아니다.
- 저장소에 LICENSE 파일이 없다. 공개 사이트로 쓸 코드의 이용 조건은 사용자가 정해야 한다.

## 6. 명령

```
python web/build.py                              # var/pages
python web/serve.py                              # http://127.0.0.1:8840/drumscribe/
pytest -q
node tests/<이름>.mjs                             # 22개
python var/qa/round-w1/same.py                   # W2 detect, attacks 전후
python var/qa/round-w1/pc/c1.py <폴더> <출력>      # W2 analyse 전후
node var/qa/round-w1/pc/<이름>.mjs                # W2 round-b3 화면 시험의 사본
python var/qa/round-w1/parity_pc.py              # W1 PC 쪽
node var/qa/round-w1/parity.mjs, outline.mjs     # W1
node var/qa/round-w1/flows.mjs, tools.mjs        # W3, W4
node var/qa/round-w1/weights.mjs                 # W5, 다른 일 없이
node var/qa/round-w1/broken.mjs, extra.mjs       # W6
node var/qa/round-w1/screens.mjs a|b|c           # W7
```

## 독립 검수 (2026-12-26, Claude Opus 5.6)

- 전체 `pytest`를 셋으로 나눠 3번 돌려 모두 567건 통과·26건 건너뜀. 서버·녹음·웹 시험은 4개씩 겹쳐 2번, 따로 3번 더 돌려 모두 통과했다. 구현 중 1번 나온 원인 모를 실패는 다시 나오지 않았고, 원인은 여전히 모른다.
- `screens` a·b·c, `flows`, `broken`, `parity` 통과. 같은 커밋을 다른 폴더에 빌드해 내용이 같다.
- PDF 넣기부터 악보 결과와 재생까지 따로 만든 시험으로 확인했다. 다른 사이트 요청 0, 404 0, 예외 0, 저장된 자료 0.
- 빌드한 파일과 이 브랜치의 변경·커밋 글에서 사용자 악보 제목, 접속 주소, 로컬 경로를 찾아 0건이었다. 외부 action 4개는 공식 태그의 커밋과 같다.
