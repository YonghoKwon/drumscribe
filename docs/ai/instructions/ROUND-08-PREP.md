# 지시서 ROUND-08-PREP: 새 확인용 정답 만들기와 Shut down 정답 재판독

- 작성: Claude, 2026-11-17
- 실행: Codex (gpt-6.1-sol · high), ROUND-08과 **병행하는 별도 세션**
- 상위 문서: `ROUND-01.md` 7절 보호 규칙, `ROUND-02.md` 2절 참고 자료 취급 규칙, `ROUND-05-PREP.md`(정답 옮겨 적기 방식), `ROUND-06.md` 3절 C(소리 기준 시계), `docs/ai/reviews/ROUND-07-claude-review.md`
- 이유: ROUND-07에서 피차일반을 확인용으로 썼으므로 ROUND-08에는 새 확인용이 필요하다. 또 Shut down 정답에 킥 오류가 있을 가능성이 크다.

## 1. 병행 작업 제약 (가장 중요)

- 다른 Codex 세션이 `C:\Project\drumscribe-round07`에서 ROUND-08을 진행 중이다. 그 폴더와 `C:\Project\drumscribe`에서 **git 상태를 바꾸지 않는다**(읽기만). 추적되는 파일을 고치지 않는다.
- 쓰기는 `C:\Project\drumscribe\var\real\` 아래 새 폴더(`hama/`, `oort/`)와 `shutdown/`의 **새 파일**에만 한다. 기존 정답 파일과 `freeze.json`은 수정하지 않는다. 도구는 그 폴더 안에 둔다.
- **PDF 가져오기 코드(`backend/app/scores/`)를 실행하지 않고, 그 결과(`var/qa/round07/`, `var/scores/`)도 열지 않는다.** 단, 2절의 재판독 목록을 만들 때만 `differences.json`의 마디 번호와 두 후보를 읽는다. **모델 추론·분리(GPU)를 하지 않는다.**
- 8000번 서버를 건드리지 않는다. 패키지를 추가하지 않는다(PDF 렌더링은 이미 설치된 `pypdfium2`를 쓴다).

## 2. Shut down 정답 재판독 (블라인드)

1. `C:\Project\drumscribe-round07\var\qa\round07\pdf\shutdown\lv{1,2}\differences.json`, `cheongrok\lv{1,2}\`, `gaehwa\lv3\`에서 불일치 마디 목록을 만든다. 다른 세션이 이 파일을 다시 만들 수 있으므로 **시작하자마자** `var/real/round08-prep/`로 복사해 그 사본만 쓴다.
2. 마디마다 PDF 영역을 높은 배율로 그리고, 정답 쪽과 가져오기 쪽 후보를 **무작위로 A/B로 이름 붙여** 어느 쪽이 어느 것인지 모르는 상태로 읽는다. 둘 다 틀렸으면 직접 읽은 내용을 적는다.
3. 결과를 `var/real/<곡>/lv{n}.reference.v2.json`(기존 형식, 바뀐 마디만 다름)과 `lv{n}.adjudication.json`(마디별 A/B 판정, 근거, 판독 확신도)으로 저장하고 SHA256을 `freeze-v2.json`에 적는다. 기존 v1 파일은 그대로 둔다.
4. 판정 뒤 몇 마디(최소 10%)를 무작위로 골라 다시 읽어 일치율을 기록한다.

## 3. 새 확인용 정답: 하마 Lv1~3, 오르트구름 Lv1~3

자료 (사용자 폴더, 읽기만):
- 악보: `C:\Users\ho270\OneDrive\바탕 화면\드럼 악보\악보_열드럼\`의 `루시(LUCY)_-_하마_Lv1.pdf`, `_Lv2.pdf`, `_Lv3.pdf`, `윤하_-_오르트_구름_Lv1.pdf`, `_Lv2.pdf`(Drum Solo 판이 아닌 것), `_Lv3.pdf`
- 영상: `C:\Users\ho270\OneDrive\바탕 화면\드럼 영상\`에서 이름으로 찾는다. 하마 Lv1 `(드럼 쉬운버전) LUCY(루시) - 하마(Hippo) Lv1 ...`, Lv2 `LUCY(루시) - 하마(Hippo) Lv2 ...`, Lv3 `(원곡보강) LUCY(루시) - 하마(Hippo) Lv3 ...`; 오르트구름 Lv1 `(드럼 쉬운버전)윤하(Younha) - 오르트구름 Lv1 ...`, Lv2·Lv3 `윤하(Younha) - 오르트구름 Lv2 ...`, `... Lv3 ...`

작업은 `ROUND-05-PREP.md` 3절 1~6과 같다(사람이 PDF를 눈으로 읽어 옮김, 전체 마디, 반복 펼침, 16분 격자 밖 음표와 애매한 음표 표시, 악기·기호 조사, 음원 추출, 다시 그려 대조, 무작위 8마디 재판독, `freeze.json`). 추가로:

- 악보의 X 음표가 어느 줄 위치에 있는지와 그것을 무슨 악기로 읽었는지, 그 근거(범례, 글자 표기, 연주 영상)를 곡마다 적는다.
- **소리 기준 시계**: `ROUND-06.md` 3절 C에서 커밋으로 고정한 방법(정답 킥·스네어 위치와 신호 onset 강도의 상관, 모델 출력 사용 금지)을 그대로 적용해 첫 박 시각을 정하고, 영상 커서 기준값과의 차이를 적는다. 그 방법의 스크립트가 저장소에 있으면 읽기만 하고 복사해 쓴다.
- 영상 앞의 채널 징글 구간, 연주가 악보와 다른 구간(즉흥, 생략)을 기록한다.

## 4. 보고

- `var/real/round08-prep-report.md`(한국어): 재판독 결과(곡·레벨별 바뀐 마디 수, A/B 중 어느 쪽이 맞았는지 집계, 확신도, 재판독 일치율), 새 정답 6개의 BPM·마디 수·악기별 타격 수·필인 수·제외 음표 수·X 음표 대응, 시계 보정 값, 영상 일치 여부, 남은 불확실성.
- 다 끝나면 `var/real/round08-prep-done.json`에 완료 시각과 모든 새 파일의 SHA256을 적는다. ROUND-08 세션은 이 파일이 생긴 뒤에만 확인용을 돌린다.
- 최종 메시지는 30줄 이내 요약.
