# ROUND-UX3 검증 결과

실행 모델로 지정된 값은 gpt-6.2-sol · medium이다.

## 0. 기준선

- Python `-m pytest -q --basetemp=var/qa/round-ux3/pytest-base -o cache_dir=var/qa/round-ux3/cache/pytest`는 440건 통과, 26건 건너뜀, 실패 0건이었다. 건너뛴 항목은 평가 음원·MIDI·평가 산출물과 모델 등이 없는 15건, FIX1의 별도 로컬 기준값이 없는 10건, F5B 합성 시계 자료가 없는 1건이다.
- `node`로 `tests/*.mjs` 20개를 각각 실행했다. 실패한 파일은 없었다.
- `node var/qa/round-ux3/baseline.mjs`로 격리 서버와 Chrome에서 7개 뷰포트의 채보 결과, 연주 점검 준비·연습·결과를 촬영했다. 393px 세로는 아래 34px, 852px 가로는 좌우 59px와 아래 21px를 CDP로 적용했다. 사진 35장과 로그는 `var/qa/round-ux3` 아래에 있다. 모델 추론 대신 FIX1 합성 온셋을 기존 비교기에 넣어 만든 결과를 브라우저에 응답했다. 기준 화면의 채보 결과는 표와 그래프를, 연주 점검은 한 줄 요약과 악보 표시를 보인다.
- `python var/qa/round-ux3/server-baseline.py`로 FIX1 합성 연주 45건을 구간과 리비전 인자 유무 두 방식으로 처리해 기존 전체 결과 객체 90개를 저장했다.
