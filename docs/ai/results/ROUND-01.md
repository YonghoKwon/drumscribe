즉시 보고: ROUND-01의 0~6단계 수행과 결과 작성 완료. G1/G2/G5/G6 PASS, 정확도 G3/G4/G7 FAIL. 기준을 바꾸지 않았으며 정확도 미달의 수용 여부는 사용자 결정 사항이다. 7단계 첫 리뷰·PR·병합은 수행하지 않았다.

# ROUND-01 실행 결과 — 0~6단계

- 기록: 2026-11-16 13:41:52 KST; 작업 위치 `C:\Project\drumscribe`; 보고 모델 `gpt-6.1-sol high`.
- 코드·설정·평가 증거 기준 커밋: `1d5be2f1bff5b5cc623f98861e1cd2ba313c9392` (`feat/round-01-pipeline`, origin push 완료). 본 결과·최종 진행표는 그 다음 보고 커밋에 기록한다.
- main 최초 커밋: `c0bf6d6` (README.md와 .gitignore 두 파일만). 승인 지시서 커밋: `6881af7`. main에 이후 직접 커밋하지 않았다.
- 원 지시서 SHA256: `E767D8B356B8661244C85F04C4ED18FA17E76D209202F5E5A2E34CA74E5C034A` (시작·종료 동일).

## 게이트

| 게이트 | PASS/FAIL | 실측값 | 고정 기준 |
|---|---|---|---|
| G1 | PASS | 19 passed, 38.13s | 전체 테스트 통과 |
| G2 | PASS | 실제 curl HTTP 200, 127.0.0.1:8765/health | HTTP 200 |
| G3 | FAIL | micro 0.543470; kick 0.787554, snare 0.597730, hat 0.147174; 곡 평균 0.555276 | micro ≥0.85; 각 ≥0.75; 곡 평균 ≥0.80 |
| G4 | FAIL | micro 0.561123; kick 0.629834, snare 0.669183, hat 0.284693; 곡 평균 0.631580 | micro ≥0.75; 각 ≥0.65; 곡 평균 ≥0.70 |
| G5 | PASS | 28곡·1210마디 길이 오류 0건; 기보 테스트 8 passed (0.21s) | 평가 전 곡 마디 오류 0 |
| G6 | PASS | 실제 WAV 1곡·밴드 MP3 1곡 API→MusicXML 성공 2/2; 3 passed (37.26s) | 각 1곡 성공 |
| G7 | FAIL | 아래 세부 표 참조. 탐 묶음만 F1 0.60 이상 | 대상 각각 F1 ≥0.60, 정답 ≥30타격 |

단계 수행 완료는 품질 게이트 전체 통과를 뜻하지 않는다. G3/G4/G7의 FAIL은 실제 측정에 따른 결과이며 미측정을 0으로 적은 것이 아니다.

## 세부 악기 실측

| 악기 | 드럼 전용 F1 | 정답 타격 | G7 판정 | 밴드 F1 (보고만) | 밴드 정답 |
|---|---:|---:|---|---:|---:|
| 크래시 | 0.000000 | 30 | FAIL | 0.000000 | 1 |
| 라이드 (벨 병합) | 0.039526 | 495 | FAIL | 0.290196 | 430 |
| 오픈 하이햇 | 0.000000 | 51 | FAIL | 0.163934 | 43 |
| 클로즈 하이햇 | 0.100211 | 927 | FAIL | 0.269188 | 616 |
| 탐 묶음 | 0.623229 | 1060 | PASS | 0.712435 | 908 |

| 보고 전용 탐 | 드럼 전용 F1 | 정답 | 밴드 F1 | 정답 |
|---|---:|---:|---:|---:|
| 하이 탐 | 0.188034 | 107 | 0.235294 | 99 |
| 미드 탐 | 0.291729 | 356 | 0.323529 | 289 |
| 플로어 탐 | 0.429561 | 597 | 0.456000 | 520 |

밴드 세부 수치는 지시서대로 보고만 하며 G7 판정에 적용하지 않는다. 밴드 crash는 n=1로 표본도 부족하다. 드럼 전용 G7 대상은 모두 n≥30을 확보했다. 라이드 벨은 모델에서 라이드에 병합되어 개별 표기 미지원이며 대응표·범례·README에 명시했다.

## 평가 조건과 데이터

- E-GMD v1.0.0: 공식 test split, 4/4, 20개 음원(15개 서로 다른 연주), 키트 3종 `60s Rock, 808 Simple, 909 Simple`. 음원 길이 합 1640.888617s.
- 키트별 4개 고정 시드 순서의 초기 연주를 고른 뒤, 정답 MIDI에서 부족한 G7 타격을 보충하는 곡만 같은 순서로 추가했다. 예측을 보기 전에 `149f969`에 목록·정답을 커밋했다. 결과에 맞춰 곡을 고르지 않았다.
- 밴드: STAR preview 공식 ZIP에는 mix가 4개라 최소 8곡을 충족할 수 없었다. 승인된 합성 예비안 8개 서로 다른 MIDI 연주를 사용했다. 합 941.900227s. 원 STAR preview 8곡 평가로 표시하지 않는다.
- GeneralUser GS 2.0.3 + FluidSynth 2.6.2, 프로그램 0/8/16 순환, 44100Hz, reverb/chorus off. 공개 반주 stem 4개를 정렬·순환하고 짧으면 반복했다. drum gain 1.0, backing gain 0.5, 합 전체 0.95/max(1,peak). 독립 pilot의 선행 지연 31 samples(0.702948ms)를 동일 제거했다. 모델 출력으로 시각을 맞추지 않았다.
- 합성 목록·gain·해시는 추론 전에 `8758f84`에 커밋했다. 재생성 시 WAV PEAK 메타데이터의 시각만 달랐고 8곡 모두 PCM 차이는 0이었다. 초기 시각을 메타데이터에 보존해 파일 SHA도 최초 값 그대로 재현했다. 곡·오디오 샘플·기존 오디오 SHA는 바꾸지 않았다.
- raw onset, 같은 클래스, ±0.050s 이내 최대 개수의 일대일 매칭. 양자화 전 판정. basic은 kick/snare(+side stick)/hat(closed+open+pedal). G7 탐은 3종 묶음, ride는 원 모델의 벨 병합 정책을 추론 전에 문서화했다.
- G3 TP/FP/FN=4282/2221/4973; G4=1898/645/2324. 클래스·곡별 전 수치는 evaluation/results/*.json에 보존한다.
- 최초 실제 CUDA 채보 시간 합: 드럼 316.285107s, 밴드 182.717254s; 밴드 Demucs 분리 16.584003s. 이후 게이트 재확인은 오디오 SHA·모델 버전이 일치하는 원시 캐시를 재집계했다.

## 환경·모델과 예비안

- 전용 conda `drumscribe`: Python 3.12.16, PyTorch/TorchAudio 2.8.0+cu128, ffmpeg 9.0.2. RTX 4070 Ti 12282 MiB, 드라이버 621.01. CUDA 512×512 ones matmul 결과 512.0 확인. 설치 잠금은 conda-win-64.lock.txt 및 requirements-lock.txt(125 distributions). pip check 통과.
- 주력 ADT_STR 1.0.0 / setting-tau-0.8 유지. 소스 `77dbef225e7029478ebfb916f20c7a00274f0f12`, HF revision `a33c5c6b191a4ca1e0f6dc22140947485eb36ce8`. 가중치 SHA256 `f94d1773d929166e0a3f63d305975aa6667512f8a71d7706872e1f8b23ca930b`. v1.0.0 Git 태그가 없어 선언 버전 1.0.0의 소스 SHA로 고정했다.
- 실제 10초 E-GMD smoke: ADT 47개 이벤트, 4.300307s; Demucs htdemucs 유한 출력, 6.873408s. beat-this 예비안 시도 포함 10.819789s, librosa 24박, BPM 139.674831. docs/smoke-models.json에 조건·수치 보존.

| 항목 | 사용한 예비안과 이유 |
|---|---|
| 박자 | beat-this 1.1.0 final0 공식 서버 HTTP 500 → librosa 1.0.1 + 수동 첫 박 |
| 기보 | music21 10.5.2가 14개 MIDI percussion 정의를 1개로 병합 → xml.etree 직접 생성. 기대값 14를 유지해 수정 후 통과 |
| 밴드 데이터 | preview 4곡 부족 → 공개 샘플 MIDI 합성 + 공개 반주 고정 gain 8곡 |
| 합성 렌더러 | conda-forge Windows fluidsynth PackagesNotFound → 공식 포터블 2.6.2를 var/tools 안에서만 사용, 해시 검증 |
| 사용하지 않은 예비안 | ADTOF, openunmix, VexFlow, CPU 전환, 별도 conda 환경은 사용하지 않음. E-GMD 실제 음원 부분 다운로드 성공 |

모델 코드·가중치 및 데이터 라이선스는 docs/licenses.md에 기록했다. ADT_STR은 CC BY-SA 4.0이고 ADTOF 비상업 모델은 사용하지 않았다. 합성 평가 반주에는 STAR의 개별 비상업·동일조건 공유 조건이 적용된다.

## 실행 명령과 확인 증거

아래 Python 명령은 저장소 루트에서 전용 `C:\Users\ho270\anaconda3\envs\drumscribe\python.exe`로 실행했다. 원본 argv·종료 코드·시간은 docs/verification/commands.json에 있다. `pytest -q`와 동일한 진입점인 `python -m pytest -q`를 사용했다.

```text
conda create -n drumscribe --override-channels -c conda-forge python=3.12 pip ffmpeg -y
python -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r var/tmp/adt-requirements.txt demucs==4.1.0 beat-this==1.1.0 music21 fastapi uvicorn python-multipart pytest httpx librosa
python scripts/fetch_models.py
python scripts/smoke_models.py
python scripts/prepare_egmd.py
conda install -n drumscribe --override-channels -c conda-forge --freeze-installed fluidsynth -y
python scripts/fetch_renderer.py
python scripts/prepare_band.py
python scripts/fetch_vendor.py
python -m pip install --no-warn-script-location websocket-client==1.9.0
python -m pytest -q
python -m evaluation.run --set drums_only
python -m evaluation.run --set band_mix
python -m evaluation.run --set drums_only --detail
python scripts/render_evaluation.py drums_only
python scripts/render_evaluation.py band_mix
python -m pytest -q tests/test_notation.py
python -m pytest -q tests/test_e2e.py
python -m backend.app.pipeline var/tmp/smoke-10s.wav --output var/qa/cli-events.json
python scripts/browser_smoke.py
python -m pip check
python scripts/lock_environment.py
python scripts/verify_gates.py
```

G2 실제 서버/요청(browser_smoke가 순서대로 실행하고 종료):
```text
python -m backend.app --port 8765
curl.exe -sS -o var/qa/health.json -w %{http_code} http://127.0.0.1:8765/health
```

G3/G4/G7 CLI 종료 코드는 실제 FAIL을 나타내는 **1**이다. 이를 성공으로 바꾸지 않았다. G5/G6 및 의존성 검사는 0. Node/npm 명령은 사용하지 않았다. PowerShell 스크립트의 -ExecutionPolicy Bypass는 해당 프로세스 한정이며 시스템 실행 정책을 변경한 Set-ExecutionPolicy 명령은 실행하지 않았다.

## API·UI 자체 확인

- 실제 모델 API 성공: 드럼 WAV 24.528584s / 138이벤트 / 22마디, 밴드 MP3 11.438500s / 208이벤트 / 23마디. 각 보정 후 raw.json SHA와 원시 onset 보존, revision 1→2. 모델 mock 없음.
- 실제 Chrome/157.0.8103.78 로컬 HTTP UI: WAV 10초 업로드, OSMD SVG 1페이지, BPM 98·첫 박 0.25s 보정, 원시 SHA 유지. JavaScript 예외 0. 390px 폭에서 본문 넘침 없음, 악보 영역 좌우 스크롤 확인.
- 14개 악기 glyph는 **별도의 합성 기보 fixture**로 x/circle-x(o)/diamond 및 범례를 눈으로 확인했다. 실제 음원 채보 정확도 검증과 혼동하지 않는다. 범례가 한 줄로 잘리던 문제를 multiline words로 수정해 재확인했다.
- 인쇄 버튼 연결은 native 대화상자를 열지 않도록 window.print 호출을 포착해 검사했고, 실제 print CSS에서 조작 UI 숨김·악보 표시를 확인했다. 실제 프린터 출력은 미검증.
- 브라우저 프로필·스크린샷은 var/qa, 작업·업로드·모델은 var 안에만 기록했다. 테스트 서버·브라우저는 종료했다. 스크린샷 경로와 API 근거는 docs/verification/{browser-proof,e2e-proof}.json에 있다.

## 보호 범위·남은 작업과 사용자 결정

- 보호 지시서 수정 없음. 전역 PATH, 방화벽, 인증서 저장소, mkcert -install, 기존 conda 환경, 전역 Python 패키지 변경 없음. 다른 C:\Project 하위 폴더 읽기·쓰기 없음. 비밀정보·개인키·음원·MIDI·모델 가중치·업로드 파일 커밋 없음. 코드 문법, git diff --check, 보호 아티팩트/비밀 패턴 검사를 통과했다.
- 실행 중 외부에서 추가된 미추적 docs/ai/instructions/ROUND-01-FIX-A.md는 읽어 실행하거나 수정·스테이징·커밋하지 않고 보존했다. 확인 SHA256: 14C3343757EE999DE708F958B367AE6D7454F0ED6E5EF8FD4406C41B1CC058E5. 최종 working tree에는 이 보호 파일만 미추적으로 남기는 것이 예상 상태다.
- 이번에 git push 실패는 없었다. main은 초기 커밋 그대로이며 모든 후속 작업은 기능 브랜치에만 커밋·push했다. PR 생성·병합 없음.
- **사용자 결정 필요:** G3/G4/G7 정확도 미달을 현재 초안으로 수용할지, 다음 회차 개선을 요청할지. 임계값·허용 오차·테스트 기대값을 낮춰 통과시키지 않았다.
- **사용자 실기기 작업:** 같은 Wi-Fi iPhone/iPad Safari 업로드·녹음·악보·인쇄 확인, 방화벽 포트 허용, mkcert CA 설치 및 기기 신뢰 설정. docs/setup-iphone.md에 직접 수행 순서를 적었다. 자동 Chrome 모바일 폭 검사는 Safari 실기기 검증을 대신하지 않는다.
- 7단계 첫 리뷰는 별도 Codex 세션에서 수행할 예정이므로 이번에는 미실행이다. CI/원격 배포·모델 학습·유료 API·실시간 채보도 수행하지 않았다.
