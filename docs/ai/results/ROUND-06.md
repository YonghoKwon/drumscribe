즉시 보고: A 일부 완료, B→E 미착수. Computer Use가 Windows 브라우저 URL을 확인하지 못해 이번 턴 종료를 요구했다. 미완료 항목을 PASS로 보고하지 않는다.

# ROUND-06 중간 결과·인계

브랜치 `feat/round-06-integration`, 기준 `9bd6549`. 원격 fetch 후 `origin/feat/round-06-practice`→`origin/feat/round-06-notation` 순서로 충돌 없이 병합했다. PR 생성·main 병합 없음. 지시서 내용 수정 없음(원격의 ROUND-06 원문은 병합으로 들어옴).

## A 검증

- 통합 직후 전체 pytest **105 passed / 105.03초**, 원본 호환 모드, 실제 모델 E2E 포함. `var/logs/round06/full.xml`, `var/logs/round06-full.log`.
- 리뷰 보완 뒤 관련 테스트 **11 passed / 5.75초**. `var/logs/round06/review.xml`. 보완 후 전체 테스트 재실행은 남았다.
- 별도 실제 서버 `http://127.0.0.1:8766`, Python PID 58980, 격리 작업 경로 `var/qa/round06/api`. 8000 PID 25300 보존. 이 서버는 리뷰 수정 후 실행했으나 브라우저 업로드를 완료하지 못했다.
- 브라우저 도구 호스트 unavailable, Brave 최소화 복구 실패 뒤 Chrome 실행. 최종 도구 오류: `Computer Use has been stopped for this turn because it could not determine the current browser URL on Windows with enough confidence to enforce policy. Stop your work and send a final message noting why Computer Use ended.` 직접 브라우저 수용검사 미완료. Chrome/Brave를 실행했지만 시스템·보안 설정 변경 없음.

저장된 동일 원시 이벤트로 두 버전의 박자/기보를 다시 계산했다. 피차일반은 **R1/R2 기하 지표만** 재생했고 패턴 F1은 재측정하지 않았다. 이 시점에 시계 보정 또는 모델 재선택 없음.

| 곡·레벨 | 마디 차이 수정 전→후 | 첫 박 오차(초) 수정 전→후 | R2 전→후 |
|---|---:|---:|---|
| Shut down Lv1 | 0→0 | 0.002512→0.002512 | PASS→PASS |
| Shut down Lv2 | 0→0 | 0.001572→0.001572 | PASS→PASS |
| 청록 Lv1 | 0→0 | 0.004491→0.004491 | PASS→PASS |
| 청록 Lv2 | +1→+1 | 0.003747→0.003747 | PASS→PASS |
| 개화 Lv1 | -86→+7 | 51.746712→11.018574 | FAIL→FAIL |
| 개화 Lv2 | -85→+7 | 51.800712→10.968276 | FAIL→FAIL |
| 개화 Lv3 | -86→+7 | 51.800133→10.972119 | FAIL→FAIL |
| 피차일반 Lv1 | -84→-6 | 8.606841→8.608563 | FAIL→FAIL |
| 피차일반 Lv2 | -84→-5 | 8.603752→8.606434 | FAIL→FAIL |
| 피차일반 Lv3 | -84→-5 | 8.606849→8.605555 | FAIL→FAIL |

정밀 수치는 [수정 전후 원본](../../verification/round-06-beats-real.json)이 우선한다. 양 끝 짧은 구간만 제외하고 곡 중간 쉼을 유지하므로 개화·피차일반의 잘림은 줄었으나, 첫 박/연주 구간 문제는 남았다. R1은 10레벨 전부 PASS. G5 공개 28곡 양 버전 오류 0건; 실제 10레벨의 기보도 로컬 저장했다.

| 게이트 | 현재 판정 | 근거·제한 |
|---|---|---|
| G1 | PASS(통합 직후) / 보완 후 전체 미검증 | 105/105, 보완 관련 11/11 |
| G2 | PASS | 별도8766 기동, HTTP health 200 확인 |
| G3 | FAIL | micro 0.839072, 곡별 평균 0.833831; 두 beats 수정 전후 동일 |
| G4 | PASS | micro 0.818457, 곡별 평균 0.826603; 동일 |
| G5 | PASS(공개 세트) | 28곡 수정 전후 오류 각각 0; 최종 B 이후 재검증 필요 |
| G6 | PASS(통합 직후) | 전체 테스트의 실제 모델 drums/band/auto/auto_drums E2E. 실제 브라우저 검증은 별도 미완료 |
| G7 | FAIL | crash .446281, ride .927757, open_hat .735010, closed_hat .724092, tom .907348; 동일 |
| G8 | FAIL | high_tom .429448, mid_tom .434783, floor_tom .732673; 동일 |
| R1 | PASS(A) | 10레벨 모두 ±2% 이내 |
| R2 | FAIL | 위 표; 판정 변화 없음 |
| R3, R6 | 이번 회차 미검증 | ROUND-05에서는 모두 FAIL. 시계 보정 후 재측정 전 |
| I1 | 미검증 | 실제 Range/재생선/연주점검/4종 표기 렌더링 미완료 |

공개 세트 원시 ±50ms 정확도는 캐시를 다시 채점했고 ROUND-05와 micro·각 클래스·세부·곡별 평균 및 G8 전부 완전 일치했다. [공개 결과](../../verification/round-06-public.json), [G8](../../verification/round-06-g8.json). 문턱·허용오차·기존 테스트 기대값 변경 없음.

## 독립 리뷰 확인과 보완

현재 준비된 1,896개 입력은 동결 목록·분할·경로·stem 해시 대조를 통과했다. 평가 연주 중복 0, 사용자자료 경로 0. 실제 누출은 발견하지 않았다. 과거 학습 시점 prepared.json과 현재 파일의 동일성은 소급 증명하지 못한다.

학습 진입 전에 이 검사를 강제하고 체크포인트에 prepared 해시를 넣어 재개 시 대조하도록 했다. 해시 없는 과거 학습 체크포인트는 앞으로 자동 재개하지 않는다. 추가 학습은 하지 않았다. 모델 캐시를 경로와 파일 내용 해시로 구분하고, ROUND-04 최종 평가가 기본 모델 설정을 자동 변경하지 않도록 했다. 미세조정 해시 불일치는 오류로 닫는 동작을 유지한다. 가중치 부재 시 원본 복귀는 기존 동작을 유지한다.

Shut down/청록 Lv1·2의 ROUND-03/04 stem **파일 SHA는 4쌍 모두 다르지만 디코딩 샘플은 4쌍 모두 완전 일치**했다. 파일 헤더 차이와 음향 입력 차이를 구분한다. 이 비교는 고정된 후처리를 포함한 구성 비교이며 가중치만의 효과로 해석하지 않는다. 학습은 과거 로그상 최소 두 번 재개됐다. 이웃 평가 연주가 없는 부분의 별도 집계도 [리뷰 증거](../../verification/round-06-review.json)에 보존했다.

## 남은 순서와 재개

1. A부터 재개: 보완 후 전체 pytest, 실제8766 HTTP Range 검사, 청록 Lv1 실제 업로드→악보→같은 음원 연주점검→결과 화면, 재생선·4종 표기 렌더링을 확인한다. 고스트는 파일에만 표시되고 OSMD가 그리지 않는 알려진 제한이므로 확인 후 처리한다. 브라우저 URL 정책 검증이 가능한 새 세션/도구가 필요하다. 서버8766이 살아 있으면 그대로 사용하고, 없으면 `python scripts/isolated_server.py --port 8766 --job-root var/qa/round06/api`로 띄운다. 8000은 건드리지 않는다.
2. B: 조정용만으로 일반 도입부 제거/전체 주기성 규칙을 정하고 확인 전에 커밋한다. 기존 첫 박 입력은 quantize가 앞의 이벤트를 선행 마디로 보존하므로 앞부분 건너뛰기에 충분하지 않다. 디자인을 유지하며 명시적 악보 시작 위치가 필요하다. 네 곡 R2 재검증. 확인 수치로 규칙을 재선택하지 않는다.
3. C: 모델 예측 없이 정답 킥·스네어와 신호 onset 에너지의 상관, 기존 시계 ±0.25초 검색, 16분 반 칸 미만 차이는 기존 시계 유지하는 동일 방법을 **먼저 문서·코드로 커밋**한다. 아직 방법 커밋·시계 보정·개화 도입부 음향 판정은 하지 않았다. 정답 파일 내용은 수정하지 말고 시계 overlay를 var/real에 따로 쓴다. 피차일반은 이 뒤에만 ‘시계 보정 후 재측정’으로 기존 수치와 나란히 기록한다.
4. D: 원본/미세조정/ROUND-05 고정 real_songs의 보정 후 10레벨 표와 악기별 득실 작성, 재선택 금지. 4분 곡 처리시간 89.292초는 ROUND-05 값이며 이번 회차 재측정·최적화는 미실행이다. 세 구성 표는 아직 없다.
5. E: 최종 전체 게이트·보호·UTF-8 검증, 사용자 변화/결정과 커밋 목록 작성·푸시. 현재 기본은 original이며 8000에 새 기능을 배포하지 않았다. 새 사용자 기능은 병합됐지만 직접 수용검사는 아직 끝나지 않았다.

재현: conda `drumscribe`의 Python으로 `python -m scripts.round06_verify beats`, `review`, `public`. 모두 저장 이벤트를 사용하며 C 재측정은 포함하지 않는다. ROUND-05 workflow/confirmation은 다시 실행하지 않는다. `scripts/paths.ps1` dot-source는 현재 서명 정책에 막혔고 정책을 변경하지 않았다. `backend.app.runtime`이 프로세스 내부 캐시·임시 경로를 설정하므로 conda Python을 직접 사용한다.

사용자 결정은 아직 요청하지 않는다. A→E 구현·검증을 먼저 끝내야 기본 구성 비교와 실패 게이트 수용을 판단할 수 있다.
