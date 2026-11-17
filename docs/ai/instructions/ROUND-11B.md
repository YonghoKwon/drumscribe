# 지시서 ROUND-11B: 실제 「너를 보내고」 PDF에 맞추기

- 작성: Claude, 2026-11-17
- 실행: Codex (gpt-6.1-sol · high). 같은 시간에 정답 만들기 세션(아래 PREP)과 ROUND-12 세션이 따로 돈다.
- 상위 문서: `ROUND-11.md`, `docs/ai/results/ROUND-11.md`
- 브랜치: `feat/round-11-outline-pdf`(8478ac6)에서 `feat/round-11b-outline-real`, 작업 폴더 `C:\Project\drumscribe-outline`. 이 지시서를 내용 변경 없이 먼저 커밋한다. PR 생성과 머지는 하지 않는다.
- 사용자 요청: 「너를 보내고」 PDF로 연습하고 싶다. ROUND-11은 직접 만든 시험 PDF에서는 절반이 맞았지만 실제 두 파일은 마디 길이가 맞는 비율이 8%·24%였다.

## 1. ROUND-11 결과에서 확인된 원인

- 실제 "Microsoft Print to PDF" 파일은 시험 PDF와 다르다: 오선이 한 줄(시스템) 전체에 걸침, 기둥과 음표 머리가 한 경로로 합쳐짐, 획이 나뉨, 글꼴 모양이 다름(예전 MuseScore 글꼴일 수 있음), 손·발 성부가 나뉨, X 음표·꼬리 누락.
- 그러므로 이번에는 **실제 두 파일을 기준으로** 맞춘다.

## 2. 작업

1. 실제 두 파일의 도형을 종류별로 목록화한다(음표 머리 모양별, 기둥 합쳐짐, 빔, 쉼표, 숫자, 반복 기호). 대표 도형을 잘라 그림으로 남기고, 어느 글꼴·어느 글리프인지 정한다. 사전에 없는 모양은 실제 파일에서 뽑은 도형으로 사전을 보충한다(사용자 파일에서 뽑은 도형 모양은 `var/`에만 두고 커밋하지 않는다. 저장소에는 그 모양을 설명하는 규칙·특징값만 넣는다).
2. 기둥과 합쳐진 머리를 분리하는 처리, 시스템 전체 오선에서 마디 나누기, 위·아래 성부를 따로 세어 마디 길이를 맞추는 처리, 붙임줄·잇단음·반복을 고친다.
3. 조정은 **마디 길이 일치 비율과 그림 대조**로만 한다. PREP가 만드는 정답(`C:\Project\drumscribe\var\real\neoreul\`)은 열지 않는다. 구현을 커밋으로 고정하고 `var/real/neoreul-prep-done.json`이 생긴 뒤에 **한 번만** 정답과 비교한다(P1, P2).
4. ROUND-11의 시험 PDF 18개 결과와 기존 글자 PDF 결과(해시 18/18 동일)가 나빠지지 않아야 한다.

## 3. 게이트

| 게이트 | 통과 조건 |
|---|---|
| G1 | 기존 테스트(평가 자산이 있는 환경 기준) 통과, 글자 PDF 결과 해시 18/18 동일 |
| O1 | ROUND-11 수치보다 내려간 레벨 없음 |
| O2 | 실제 두 파일 각각 마디 길이 일치 ≥ 95% |
| O4 | 실제 두 파일, 정답 대비(1회): P1 일치, P2 micro-F1 ≥ 0.95 |
| O3 | 업로드부터 연주 점검 기준 등록까지 393px에서 동작 |

- 수치·기대값을 낮추지 않는다. 미달은 FAIL.

## 4. 보고와 제약

- 진행 `docs/ai/progress/ROUND-11B.md`, 결과 `docs/ai/results/ROUND-11B.md`(UTF-8). 30분마다 갱신.
- `C:\Project\drumscribe`(main, 8000번 서버)와 `C:\Project\drumscribe-round07`(ROUND-12)의 파일·git 상태를 바꾸지 않는다. 검증 서버는 8900~8949, **끝내기 전에 띄운 서버를 모두 끈다.** GPU를 쓰지 않는다. 사용자 PDF는 읽기만. 시스템 설정 변경 금지. Computer Use 금지.

---

# 지시서 ROUND-11B-PREP: 「너를 보내고」 정답 옮겨 적기

- 실행: Codex, ROUND-11B와 병행하는 별도 세션
- 방식: `ROUND-05-PREP.md`와 같다(사람처럼 PDF 그림을 보고 옮겨 적음, 자동 판독기 사용 금지, 전체 마디, 반복 펼침, 16분 밖 음표·애매한 음표 표시, 악기·기호 조사, 무작위 8마디 재판독, `freeze.json`).
- 자료: `C:\Users\ho270\OneDrive\바탕 화면\드럼 악보\악보_열드럼\윤도현 - 너를 보내고.pdf`, `윤도현 - 너를 보내고_쉬운.pdf` (읽기만).
- 출력: `C:\Project\drumscribe\var\real\neoreul\{normal,easy}.reference.json`과 보고서 `var/real/neoreul-prep-report.md`, 끝나면 `var/real/neoreul-prep-done.json`(완료 시각, SHA256).
- 제약: 어떤 폴더에서도 git 상태와 추적 파일을 바꾸지 않는다. PDF 가져오기 코드와 그 결과(`var/qa/`, `var/scores/`)를 열지 않는다. GPU·모델 금지. 8000번 서버를 건드리지 않는다. 쓰기는 `C:\Project\drumscribe\var\real\neoreul*` 아래에만.
