# ROUND-UX3 검증 결과

실행 모델로 지정된 값은 gpt-6.2-sol · medium이다.

## 0. 기준선

- Python `-m pytest -q --basetemp=var/qa/round-ux3/pytest-base -o cache_dir=var/qa/round-ux3/cache/pytest`는 440건 통과, 26건 건너뜀, 실패 0건이었다. 건너뛴 항목은 평가 음원·MIDI·평가 산출물과 모델 등이 없는 15건, FIX1의 별도 로컬 기준값이 없는 10건, F5B 합성 시계 자료가 없는 1건이다.
- `node`로 `tests/*.mjs` 20개를 각각 실행했다. 실패한 파일은 없었다.
- `node var/qa/round-ux3/baseline.mjs`로 격리 서버와 Chrome에서 7개 뷰포트의 채보 결과, 연주 점검 준비·연습·결과를 촬영했다. 393px 세로는 아래 34px, 852px 가로는 좌우 59px와 아래 21px를 CDP로 적용했다. 사진 35장과 로그는 `var/qa/round-ux3` 아래에 있다. 모델 추론 대신 FIX1 합성 온셋을 기존 비교기에 넣어 만든 결과를 브라우저에 응답했다. 기준 화면의 채보 결과는 표와 그래프를, 연주 점검은 한 줄 요약과 악보 표시를 보인다.
- `python var/qa/round-ux3/server-baseline.py`로 FIX1 합성 연주 45건을 구간과 리비전 인자 유무 두 방식으로 처리해 기존 전체 결과 객체 90개를 저장했다.

## 1. 서버

| 게이트 | 결과 | 근거 |
|---|---|---|
| S1 | PASS | `python var/qa/round-ux3/server-baseline.py --check`에서 새 `report`를 뺀 결과 90개가 기준과 일치했다. |
| S2 | PASS | 32마디의 1·3·12·31마디와 12마디 중간 종료는 모두 100%였다. 중간 쉼 4마디와 구간 지정 뒤 남긴 4마디는 안 침으로 집계됐다. |
| S3 | PASS | 7개 상태, 30%·50%·80% 경계, 동률 순서, 카드 묶음과 결론 경계를 확인했다. |
| S4 | PASS | 첫 마디, 마지막 마디, 쉼 마디 옆, 못갖춘마디를 포함한 테스트에서 연습 구간의 음이 8개 이상이었다. 전체 음이 8개 미만이면 가능한 마디를 모두 포함했다. |
| S5 | PASS | API 수명주기 재시작과 재접수 뒤 기록이 하나였다. 분석 실패 시 0건이며, 기존 기록 해시와 옛 결과 파일 바이트가 같았다. |
| S6 | PASS | 정상·생략·잘못된 메타데이터·경로 이탈 ID·중복·다른 악보의 같은 ID를 API에서 확인했다. |

- `python -m pytest -q tests/test_round_ux3_report.py tests/test_round_ux3_api.py tests/test_practice.py tests/test_round_fix1_state.py`에서 52건 통과했다. 서버 재시작 시험은 격리된 TestClient 수명주기를 다시 열었으며 모델 실행에는 기존 합성 온셋을 대입했다.
- 마디별 비율과 카드 기준은 연습 안내용으로 지시서의 값을 그대로 적용했다. 실제 드럼 녹음으로 보정한 값은 아니다.
