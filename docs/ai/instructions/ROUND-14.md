# 지시서 ROUND-14: MuseScore 4(Leland 글꼴) PDF 정확히 읽기

- 작성: Claude, 2026-11-17
- 실행: Codex (gpt-6.1-sol · high). 아래 PREP 세션, ROUND-13C(스캔)와 병행
- 상위 문서: `ROUND-07.md`, `ROUND-08.md`, `ROUND-10.md`, `docs/ai/results/ROUND-11B.md`
- 브랜치: `main`(da79c2f)에서 `feat/round-14-musescore4`, 작업 폴더 `C:\Project\drumscribe-ms4`. 이 지시서를 내용 변경 없이 먼저 커밋한다. PR·머지는 하지 않는다.
- 사용자 보고 (2026-11-17): 카카오톡으로 받은 악보 3개(TalkFile_…)를 올렸는데 "실제하고 좀 다르다".

## 1. Claude 검토 결과

- 세 파일 모두 **MuseScore 4(4.1.1, Studio 4.6.4)로 만든 벡터 PDF**이고 음악 글꼴이 **Leland**다. 지금까지 맞춘 악보는 MuseScore 3(MScore·Bravura)였다.
- 읽기 결과: 마디 길이 일치 「그대만 있다면」 12/60, 「사랑하긴 했었나요」 14/64, 「시작」 45/88. 리듬(기둥·빔·꼬리, 점, 잇단음) 해석이 크게 틀린다.
- 「시작」은 X 음표가 모두 오픈 하이햇(266개)으로 바뀌었다. 악보에 "Open Hi-Hat" 글자가 4번 있는데, 이것을 "이후 계속 오픈"으로 처리한 것으로 보인다. 그 글자가 어느 음표에 걸리는지 구간·위치로 판단해야 한다.
- MuseScore 4 기본 드럼 줄 위치(탐 3종, 라이드·하이햇 위치, 크로스 스틱 등)가 MuseScore 3과 다를 수 있다. 범례가 없으면 MuseScore 4 기본 드럼셋 대응을 쓴다.
- 자료(사용자 파일 사본, 읽기만): `C:\Project\drumscribe\var\real\talkfile\그대만 있다면.pdf`, `사랑하긴 했었나요.pdf`, `시작.pdf`. 「그대만 있다면」은 사용자가 스캔해 올린 한지원 편곡과 같은 악보로 보인다.

## 2. 작업

1. Leland 글리프(코드점·원점·크기)와 MuseScore 4의 그리기 방식(기둥·빔 선 두께와 기울기, 꼬리 글리프, 점, 잇단음 괄호, 다중마디 쉼표, 반복·볼타)을 조사해 지금 가져오기에 반영한다. 기존 MuseScore 3 경로 결과는 바뀌면 안 된다.
2. 줄 위치 → 악기: MuseScore 4 기본 드럼셋 대응을 추가하고, 악보의 글자 표기(Ride ->, Closed Hi-Hat ->, Open Hi-Hat)를 "지속 표기"와 "한 음표 표기"로 구분한다. 화살표(->)가 있으면 지속, 없으면 가장 가까운 음표(또는 그 마디)에만 적용하는 규칙을 기본으로 하고, 결과 문서에 근거를 적는다.
3. 조정은 마디 길이 일치와 그림 대조로 한다. PREP 정답(`C:\Project\drumscribe\var\real\talkfile-ref\`)은 구현을 커밋으로 고정하고 `var/real/talkfile-prep-done.json`이 생긴 뒤 **한 번만** 비교한다.

## 3. 게이트

| 게이트 | 통과 조건 |
|---|---|
| G1 | 기존 테스트 통과(평가 자료 있는 환경), 기존 MuseScore 3·윤곽선 PDF 결과 해시 불변 |
| M1 | 세 파일 각각 마디 길이 일치 ≥ 95% |
| M2 | 정답 대비 1회: P1(BPM, 박자표, 펼친 마디 수) 일치, P2 micro-F1 ≥ 0.95 |
| M3 | 393px 업로드부터 연주 점검 기준 등록까지 동작 |

## 4. 보고와 제약

- 진행 `docs/ai/progress/ROUND-14.md`, 결과 `docs/ai/results/ROUND-14.md`(UTF-8, 파이썬으로 쓰기), 30분마다.
- `C:\Project\drumscribe`(main, 8000번 서버), `C:\Project\drumscribe-scan`(ROUND-13C), `C:\Project\drumscribe-round07`, `C:\Project\drumscribe-outline`의 파일·git 상태를 바꾸지 않는다(var 읽기만). 검증 서버 8850~8899, 끝내기 전에 모두 끈다. GPU 금지. 사용자 파일 읽기만, 파생물 커밋 금지. 허용 라이선스만(Leland는 OFL). 시스템 설정 변경 금지. Computer Use 금지.

---

# 지시서 ROUND-14-PREP: TalkFile 악보 3개 정답 옮겨 적기

- 실행: Codex, 별도 세션. 방식은 `ROUND-05-PREP.md`와 같다(PDF 그림을 눈으로 읽어 옮김, 자동 판독기 금지, 전체 마디, 반복·다중마디 쉼표 펼침, 16분 밖 음표·애매한 음표 표시, 글자 표기(Ride ->, Open Hi-Hat 등)가 어느 음표에 걸리는지 판단 근거 기록, 무작위 8마디 재판독, `freeze.json`).
- 자료: `C:\Project\drumscribe\var\real\talkfile\` 의 PDF 3개(읽기만).
- 출력: `C:\Project\drumscribe\var\real\talkfile-ref\{geudae,saranghagin,sijak}.reference.json`, 보고서 `var/real/talkfile-prep-report.md`, 끝나면 `var/real/talkfile-prep-done.json`.
- 제약: git 상태·추적 파일 변경 금지, PDF 가져오기 코드와 결과(`var/qa`, `var/scores`) 열람 금지, GPU·모델 금지, 8000번 서버 금지. 쓰기는 `C:\Project\drumscribe\var\real\talkfile-ref*`, `talkfile-prep*` 아래만.
