# ROUND-UX2 결과

## 0단계 · 기준 화면과 회귀 검사

기준 main은 `5385673dbfceef570ff962837faa05d106b50bb0`이다. 지시서와 시안만 추가한 `67f7b55`에서 화면과 시험을 실행했다. 앱 파일은 main과 동일했다. 시안 1·2와 393×852 준비·마이크 화면을 직접 열어 비교했다. 기존 화면에는 황동색 버튼이 두 개 있었고, 마이크 화면의 BPM은 15px이었다.

| 뷰포트 | 준비 악보 | 마이크 악보 | 듣기 악보 | 설정 뒤 악보 | BPM 준비/진행 | 마디 글자 |
|---|---:|---:|---:|---:|---:|---:|
| 393×852 | 273px | 495px | 495px | 273px | 22/15px | 13px |
| 852×393 | 132px | 289px | 289px | 132px | 22/22px | 13px |
| 820×1180 | 501px | 736px | 736px | 501px | 22/22px | 13px |
| 1180×820 | 559px | 716px | 716px | 559px | 22/22px | 13px |
| 1440×900 | 639px | 796px | 796px | 639px | 22/22px | 13px |

- 촬영 20장과 전체 측정은 로컬 `var/qa/round-ux2/before/`에 있다. 파일명은 `{가로}x{세로}-{ready|microphone|listen|settings}.png`이다.
- 합성 악보 준비 명령은 `python scripts/round_k1_fixture.py var/qa/round-ux2/server`이다. `node var/qa/round-ux2/capture.mjs before`가 `scripts/isolated_server.py --port 8864 --job-root var/qa/round-ux2/server`와 CDP Chrome 8865를 실행하고 종료했다.
- `tests/*.mjs` 20개를 각각 `node`로 실행했고 모두 종료 코드 0이었다. 로그는 `var/qa/round-ux2/node-before.log`다.
- `python -m pytest -q -o cache_dir=var/qa/round-ux2/pytest-cache --basetemp=var/qa/round-ux2/pytest-before` 결과는 242 통과, 1 건너뜀, 12 실패, 추가 설정 오류 3개였다. 로그는 `var/qa/round-ux2/pytest-before.log`다. 12개는 평가 자료와 모델 소스 누락 관련이다. `test_round_t2_decode.py` 3개는 모델 소스를 읽는 설정 과정에서 오류가 발생했다.
- Python은 지정된 drumscribe 환경과 `CUDA_VISIBLE_DEVICES=-1`로 실행했다. 모델은 Codex 세션의 GPT‑6이다. 지시서의 세부 모델 ID와 추론 강도는 이 세션에서 확인할 수 없었다.
