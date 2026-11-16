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

## FIX-A

- 기록: 2026-11-16 14:02:28 KST, `feat/round-01-pipeline`. FIX-A 1·2·4절과 3절 참고 열만 수행.
- 지시서 원문 선커밋 `ea81ae9` → 43키트 분류 선커밋 `398309c` → 새 manifest·정답·코드 선커밋 `86ba3e4` → 새 세트 추론. 이 세 커밋은 추론 전에 origin에 push했다.
- 정답/곡 선택에 모델 예측을 사용하지 않았다. 모델·tau-0.8·게이트 수치·±50ms·같은 클래스 일대일 매칭은 유지했다. `onsets.total`의 iterable을 tuple로 보존한 수정은 새 참고 집계의 반복 소비 오류를 고친 것으로 매칭 변경이 아니다. 기존 v1 재집계의 모든 게이트·클래스·세부 수치는 원본과 정확히 일치했다.
- `EGMD_PITCH`는 공식 Roland 표의 22개 pitch를 모두 지원한다. 고정 upstream SHA의 ADT 26종은 한 줄씩 대조해 26/26 일치하여 변경하지 않았다. 근거 URL과 대조 표는 [MAPPING.md](../../../backend/app/notation/MAPPING.md)에 기록했다.
- velocity ≥32는 정답만 필터하고 예측 전체를 유지한 참고 집계다. 참고 값으로 PASS/FAIL을 판정하지 않는다. 모든 게이트는 전체 타격 기준이다.

### 수정 전후 게이트

| 게이트 | 수정 전 | FIX-A 후 (전체 타격) | 근거 |
|---|---|---|---|
| G1 | PASS, 19 passed | PASS, 24 passed (26.73s) | 전체 테스트, 실제 모델 E2E 포함 |
| G2 | PASS, HTTP 200 | PASS, HTTP 200 | FIX-A 후 실제 서버 curl 재확인, fix-a-health.json |
| G3 | FAIL, micro 0.543470 | FAIL, micro 0.584036 | 클래스/평균 조건 포함, 아래 비교표 |
| G4 | FAIL, micro 0.561123 | FAIL, micro 0.618014 | 클래스/평균 조건 포함, 아래 비교표 |
| G5 | PASS, 28곡/1210마디 오류0 | PASS, 28곡/778마디 오류0 | 새 평가 세트 전체 기보 생성 및 테스트 |
| G6 | PASS, 실모델 2/2 | PASS, 실모델 2/2 | 새 세트 WAV·합성 밴드 MP3 API→MusicXML, 보정 raw hash 보존 |
| G7 | FAIL | FAIL | crash/ride/open/closed/tom 각각 F1≥0.60 및 n≥30 |

### 같은 음원에서 매핑 수정 효과와 새 세트의 차이

v1은 기존 드럼 머신 포함 세트, v1 remapped는 **같은 음원·같은 원시 예측에서 정답만 수정**한 비교군이다. FIX-A는 새로운 연주/키트이므로 매핑 효과와 세트 효과를 분리해서 읽어야 한다. 새 합성 밴드는 Roland→GM 렌더 pitch 변환도 포함하므로 음원 자체가 달라졌다. v1 합성에는 22/26 무음·58의 GM 타악기 오해석 한계가 있고, remapped 비교군은 그 음원을 그대로 둔다.

| 세트 / 지표 | 수정 전 v1 | v1 정답 매핑만 수정 | FIX-A 후 전체 타격 | FIX-A 참고 velocity ≥32 |
|---|---:|---:|---:|---:|
| drums_only 3종 micro | 0.543470 | 0.610042 | 0.584036 | 0.646111 |
| drums_only 곡 평균 | 0.555276 | 0.601503 | 0.574039 | 0.616915 |
| drums_only per_class kick | 0.787554 | 0.787554 | 0.732298 | 0.760225 |
| drums_only per_class snare | 0.597730 | 0.597730 | 0.530416 | 0.665921 |
| drums_only per_class hat | 0.147174 | 0.461848 | 0.501382 | 0.538874 |
| drums_only detail crash | 0.000000 | 0.127660 | 0.348837 | 0.384615 |
| drums_only detail ride | 0.039526 | 0.039526 | 0.005814 | 0.006033 |
| drums_only detail open_hat | 0.000000 | 0.468750 | 0.528846 | 0.537897 |
| drums_only detail closed_hat | 0.100211 | 0.456442 | 0.430835 | 0.468882 |
| drums_only detail tom | 0.623229 | 0.638462 | 0.413502 | 0.424242 |
| drums_only individual_toms high_tom | 0.188034 | 0.204593 | 0.208333 | 0.215054 |
| drums_only individual_toms mid_tom | 0.291729 | 0.380634 | 0.303030 | 0.303030 |
| drums_only individual_toms floor_tom | 0.429561 | 0.509434 | 0.277778 | 0.285714 |
| band_mix 3종 micro | 0.561123 | 0.522824 | 0.618014 | 0.682348 |
| band_mix 곡 평균 | 0.631580 | 0.551399 | 0.625509 | 0.697489 |
| band_mix per_class kick | 0.629834 | 0.629834 | 0.732143 | 0.750181 |
| band_mix per_class snare | 0.669183 | 0.669183 | 0.656811 | 0.771486 |
| band_mix per_class hat | 0.284693 | 0.224536 | 0.512346 | 0.569008 |
| band_mix detail crash | 0.000000 | 0.671533 | 0.674419 | 0.674419 |
| band_mix detail ride | 0.290196 | 0.290196 | 0.029412 | 0.030488 |
| band_mix detail open_hat | 0.163934 | 0.064516 | 0.404908 | 0.407643 |
| band_mix detail closed_hat | 0.269188 | 0.194757 | 0.474676 | 0.530504 |
| band_mix detail tom | 0.712435 | 0.689655 | 0.645503 | 0.666667 |
| band_mix individual_toms high_tom | 0.235294 | 0.222222 | 0.103448 | 0.109091 |
| band_mix individual_toms mid_tom | 0.323529 | 0.126316 | 0.166667 | 0.166667 |
| band_mix individual_toms floor_tom | 0.456000 | 0.316498 | 0.542056 | 0.557692 |

밴드 세부 악기와 탐 3종 개별 값은 보고 전용이다. v1 및 v1 remapped의 velocity ≥32 참고 값도 각 evaluation/results/*_v1*.json/.md에 보존했다.

### FIX-A 클래스별 정밀도·재현율과 실패 원인

| 세트 | 평가 | 악기 | TP / FP / FN | 정답 n | 정밀도 | 재현율 | F1 | 전체 타격 판정 / 낮은 쪽 |
|---|---|---|---|---:|---:|---:|---:|---|
| drums_only | per_class | kick | 967 / 274 / 433 | 1400 | 0.779210 | 0.690714 | 0.732298 | FAIL / 재현율 |
| drums_only | per_class | snare | 606 / 117 / 956 | 1562 | 0.838174 | 0.387964 | 0.530416 | FAIL / 재현율 |
| drums_only | per_class | hat | 816 / 164 / 1459 | 2275 | 0.832653 | 0.358681 | 0.501382 | FAIL / 재현율 |
| drums_only | detail | crash | 15 / 25 / 31 | 46 | 0.375000 | 0.326087 | 0.348837 | FAIL / 재현율 |
| drums_only | detail | ride | 2 / 0 / 684 | 686 | 1.000000 | 0.002915 | 0.005814 | FAIL / 재현율 |
| drums_only | detail | open_hat | 110 / 68 / 128 | 238 | 0.617978 | 0.462185 | 0.528846 | FAIL / 재현율 |
| drums_only | detail | closed_hat | 503 / 282 / 1047 | 1550 | 0.640764 | 0.324516 | 0.430835 | FAIL / 재현율 |
| drums_only | detail | tom | 49 / 23 / 116 | 165 | 0.680556 | 0.296970 | 0.413502 | FAIL / 재현율 |
| band_mix | per_class | kick | 533 / 52 / 338 | 871 | 0.911111 | 0.611940 | 0.732143 | PASS / 재현율 |
| band_mix | per_class | snare | 622 / 101 / 549 | 1171 | 0.860304 | 0.531170 | 0.656811 | PASS / 재현율 |
| band_mix | per_class | hat | 581 / 104 / 1002 | 1583 | 0.848175 | 0.367025 | 0.512346 | FAIL / 재현율 |
| band_mix | detail | crash | 29 / 21 / 7 | 36 | 0.580000 | 0.805556 | 0.674419 | 보고만 / 정밀도 |
| band_mix | detail | ride | 10 / 2 / 658 | 668 | 0.833333 | 0.014970 | 0.029412 | 보고만 / 재현율 |
| band_mix | detail | open_hat | 33 / 22 / 75 | 108 | 0.600000 | 0.305556 | 0.404908 | 보고만 / 재현율 |
| band_mix | detail | closed_hat | 403 / 226 / 666 | 1069 | 0.640700 | 0.376988 | 0.474676 | 보고만 / 재현율 |
| band_mix | detail | tom | 61 / 10 / 57 | 118 | 0.859155 | 0.516949 | 0.645503 | 보고만 / 재현율 |

### FIX-A 실패 클래스 혼동표

혼동표는 진단 전용이다. 점수와 같은 클래스 일대일 매칭을 먼저 예약한 뒤, 남은 서로 다른 클래스 타격만 같은 ±50ms에서 시간순 일대일로 연결한다. `미검출`은 이 연결도 없는 정답, `정답 없음`은 남은 예측이다. 오분류 연결은 게이트 TP를 늘리지 않는다. 동시 타격에서는 잘못된 음색의 원인을 유일하게 식별할 수 없으므로 이 표는 가능한 혼동 설명이며 인과 판정이 아니다.

**drums_only / basic** (행=정답, 열=예측; other는 나머지 악기 합)

| 정답 \ 예측 | kick | snare | hat | other | 미검출 |
|---|---:|---:|---:|---:|---:|
| kick | 967 | 4 | 4 | 5 | 420 |
| snare | 30 | 606 | 24 | 28 | 874 |
| hat | 53 | 15 | 816 | 80 | 1311 |
| other | 51 | 9 | 78 | 122 | 637 |
| 정답 없음 | 140 | 89 | 58 | 121 | 0 |

**drums_only / detail** (행=정답, 열=예측; other는 나머지 악기 합)

| 정답 \ 예측 | crash | ride | open_hat | closed_hat | tom | other | 미검출 |
|---|---:|---:|---:|---:|---:|---:|---:|
| crash | 15 | 0 | 4 | 0 | 0 | 3 | 24 |
| ride | 8 | 2 | 12 | 66 | 1 | 60 | 537 |
| open_hat | 2 | 0 | 110 | 39 | 0 | 2 | 85 |
| closed_hat | 0 | 0 | 13 | 503 | 0 | 121 | 913 |
| tom | 1 | 0 | 0 | 8 | 49 | 42 | 65 |
| other | 8 | 0 | 25 | 122 | 7 | 1669 | 1618 |
| 정답 없음 | 6 | 0 | 14 | 47 | 15 | 326 | 0 |

**band_mix / basic** (행=정답, 열=예측; other는 나머지 악기 합)

| 정답 \ 예측 | kick | snare | hat | other | 미검출 |
|---|---:|---:|---:|---:|---:|
| kick | 533 | 5 | 0 | 6 | 327 |
| snare | 7 | 622 | 10 | 5 | 527 |
| hat | 11 | 29 | 581 | 36 | 926 |
| other | 19 | 36 | 52 | 123 | 592 |
| 정답 없음 | 15 | 31 | 42 | 25 | 0 |

### 세트·실행 조건과 정확한 명령

- 키트 전체 43개 이름 분류: 어쿠스틱 30 / 전자·불명·가공 13. SHA256(ROUND-01:kit_name) 순 첫5: manifest의 kits 순서. 곡은 기존 SHA256(ROUND-01:audio_filename) 순, 공식 test·4/4·키트당 고유연주4곡. G7 보충 규칙은 그대로이며 이번에는 초기20곡으로 전 대상 n≥30을 확보했다.
- 새 키트: Modern Funk, Acoustic Kit, West Coast (FUNK), Pop-Rock (Studio), Rockin Gate (80s). 각4곡이며 전체20개 고유 연주다. 이름 판정은 실제 음색 실측이 아니며 Custom/Hybrid/Layered 등은 보수적으로 제외했다.
- 밴드: 새 목록에서 10초 이상 첫8개 고유 연주, 기존 공개 반주4개 순환·반복, drum gain1.0/backing0.5, 0.95/max(1,peak), GeneralUser GS 2.0.3 + FluidSynth2.6.2, 프로그램0/8/16, 44100Hz, 지연31 samples 고정 제거. 새 렌더8곡 clipping0. 원 MIDI의 onset·velocity·파일 해시는 보존.
- RTX4070Ti CUDA, ADT_STR1.0.0/tau-0.8 및 htdemucs 기존 고정 SHA/가중치 사용. GPU 평가와 전체 테스트는 한 프로세스씩 순차 실행했다. 원본 v1 비교는 --cache-only로 새 추론을 금지했다.
- 원본 v1 manifest/정답/결과는 보존했고 원본 결과 스냅샷은 *_v1_original.json/.md에 있다. manifest/결과 보존 검증은 CRLF 정규화 후 내용 일치다. 새 frozen JSON은 .gitattributes에서 LF를 고정해 reference SHA가 새 Windows 체크아웃에서도 보존되게 했다.

모든 Python 명령의 인터프리터: `C:\Users\ho270\anaconda3\envs\drumscribe\python.exe`. 저장소 루트에서 실행. 준비 순서는 아래와 같고 새 세트 추론은 frozen 커밋·push 이후다.

```text
git add -- docs/ai/instructions/ROUND-01-FIX-A.md
git commit -m "docs: record unchanged ROUND-01 FIX-A instructions"
# 43개 분류를 398309c로 커밋한 뒤:
python scripts/archive_fix_a.py
python scripts/prepare_egmd.py
python scripts/prepare_band.py
python -m pytest -q tests/test_mapping.py tests/test_diagnostics.py tests/test_dataset.py --basetemp=var/tmp/pytest-fix-a-preflight
# 7 passed. 새 manifest/정답을 86ba3e4로 커밋·push한 뒤:
python scripts/run_fix_a_checks.py
```

runner가 실제 실행한 하위 명령·종료 코드·벽시계 시간:

| 명령 (python 뒤 argv) | 종료 코드 | 소요 초 | 결과 |
|---|---:|---:|---|
| `-m evaluation.run --set drums_only_v1 --cache-only` | 1 | 2.351464 | FAIL |
| `-m evaluation.run --set band_mix_v1 --cache-only` | 1 | 2.299044 | FAIL |
| `-m evaluation.run --set drums_only_v1_remapped --cache-only` | 1 | 2.493745 | FAIL |
| `-m evaluation.run --set band_mix_v1_remapped --cache-only` | 1 | 2.280960 | FAIL |
| `-m evaluation.run --set drums_only` | 1 | 2.303015 | FAIL |
| `-m evaluation.run --set drums_only --detail` | 1 | 2.249718 | FAIL |
| `-m evaluation.run --set band_mix` | 1 | 2.241408 | FAIL |
| `scripts/render_evaluation.py drums_only` | 0 | 6.506711 | PASS |
| `scripts/render_evaluation.py band_mix` | 0 | 5.759870 | PASS |
| `-m pytest -q --basetemp=var/tmp/pytest-fix-a-full` | 0 | 28.192841 | PASS |

`python -m pytest -q`는 같은 전용 환경의 `pytest -q` 진입점이다. --basetemp는 저장소 안 임시 파일 격리이며 기대값·선택·매칭을 바꾸지 않는다. 정확도 CLI의 종료1은 FAIL이며 오류를 숨긴 성공 반환이 아니다.

최초 평가 시 저장된 집계 뒤 마지막 표 출력에서 Windows cp949가 em dash를 인코딩하지 못했다. 해당 시도는 정상 게이트 종료와 구분해 fix-a-first-attempts.json에 기록했다. CLI stdout을 UTF-8로 고친 뒤 `python scripts/run_fix_a_checks.py --evaluations-only`로 평가7개를 캐시 재집계했다. 최종 CLI7개 로그에는 traceback이 없고 종료코드가 실제 판정과 일치한다. 최초 CUDA 추론 시간은 각 JSON에 보존되며 불필요한 모델 재추론·전체 테스트 반복은 하지 않았다.

새 집계의 정확한 TP/FP/FN·모델 처리시간·오디오 길이:

| 세트 | TP | FP | FN | 오디오 합(s) | 채보 합(s) | 분리 합(s) |
|---|---:|---:|---:|---:|---:|---:|
| drums_only | 2389 | 555 | 2848 | 802.002744 | 181.278524 | 0.000000 |
| band_mix | 1736 | 257 | 1889 | 665.605986 | 104.590746 | 12.986648 |

증거: [freeze](../../verification/fix-a-freeze.json), [명령](../../verification/fix-a-commands.json), [실제 E2E](../../verification/fix-a-e2e-proof.json), [실제 health](../../verification/fix-a-health.json). 전체 원시 혼동표·참고 집계·곡별 결과는 evaluation/results/*.json. 음원·MIDI·가중치·원시 예측 캐시는 Git 제외다.

실제 G2 재확인 명령(서버는 확인 뒤 종료):

```text
python -m backend.app --host 127.0.0.1 --port 8765
curl.exe -sS -o var/qa/fix-a-health.json -w %{http_code} http://127.0.0.1:8765/health
```

실측 HTTP 200, curl 종료0.

마지막으로 `python scripts/restore_egmd.py --help`(종료0), `python scripts/prepare_band.py`(종료0)를 실행했다. 새 합성8곡은 재생성 후 frozen manifest 및 모든 오디오 SHA256과 일치했다. 보호 지시서 해시·변경하지 않은 매칭 함수 AST·새 자산 해시·혼동표 대각선 TP·Python 구문·금지 아티팩트/비밀 패턴을 검사해 모두 통과했다. [최종 검사 증거](../../verification/fix-a-final-checks.json), [최초 출력 오류 구분](../../verification/fix-a-first-attempts.json)을 보존했다.

### 보호 규칙·사용자 결정·남은 항목

- 두 지시서는 원문 그대로이고 SHA256은 ROUND-01 `E767D8B356B8661244C85F04C4ED18FA17E76D209202F5E5A2E34CA74E5C034A`, FIX-A `14C3343757EE999DE708F958B367AE6D7454F0ED6E5EF8FD4406C41B1CC058E5`로 유지했다. docs/ai/instructions/ 아래 수정 없음.
- 시스템 설정·다른 C:\Project 폴더·기존 conda 환경·전역 패키지 변경 없음. 저장소 외부 쓰기 없음. 비밀정보·음원·MIDI·가중치 커밋 없음. PR 생성·병합 없음.
- **사용자 결정:** 3절 약한 타격을 앞으로 게이트 정답에서 제외할지 여부는 미결정이다. 이번에는 velocity ≥32 참고 열만 구현했고 전체 타격 게이트를 그대로 유지했다. 수정 후 G3/G4/G7 미달을 현재 초안으로 수용할지, 후속 개선을 요청할지도 사용자 결정이다.
- 기존 남은 확인: iPhone/iPad Safari 실기기 업로드·녹음·인쇄, 방화벽·인증서 신뢰 설정은 사용자가 직접 수행한다. 7단계 별도 세션 리뷰는 이번 범위 밖이다.



## REVIEW-B

### A. 독립 첫 리뷰와 수정

구현을 작성하지 않은 새 세션에서 `main..feat/round-01-pipeline` 전체 변경 범위를 검토했다. API·작업 큐·디코더·기보·프런트·평가·복원/설치 스크립트·테스트·문서와 고정 데이터/라이선스·vendor 범위를 확인했다. 대량 정답 JSON은 원 MIDI/hash 회귀 테스트로 검증하며 vendor 번들 자체의 재감사는 범위에 포함하지 않았다.

| 발견 | 수정 | 재검증 |
|---|---|---|
| 128 MiB 검사가 multipart 파싱/임시파일 생성 뒤에만 실행 | ASGI Content-Length/청크 본문 제한, multipart 임시파일 오류 정리 | 헤더·청크 초과 HTTP413, 파일별 기존 128 MiB 유지 |
| 무제한 분석 대기열로 LAN 사용자가 디스크/GPU 대기열을 소진 가능 | 업로드·대기·실행 합계 4개 예약, 오류/취소/종료 시 반환, 초과429 | 상한·예약 반환·동시 서로 다른 파일 실패 분리 |
| 외부 웹페이지의 multipart POST 및 임의 Host 허용 | 같은 출처 POST만 허용, localhost/사설IP Host만 허용 | 외부 Origin403·임의 DNS Host400 |
| ffmpeg 자동 형식 탐색에서 playlist/외부 자원 참조 가능 | file/pipe 프로토콜과 지원 컨테이너 whitelist | 실제 WAV/MP3 E2E·잘못된 WAV 거부 |
| 재시작 때 uploading 상태가 영구 잔류 | uploading도 interrupted failed 처리 | 코드 경로 확인 |

최종 `python -m pytest -q --basetemp=var/tmp/pytest-review-a-final`: **29 passed, 27.22s**. 실제 모델 WAV·밴드 MP3 업로드→MusicXML·보정 raw SHA 보존 포함. 601초 저용량 FLAC은 모델 호출 전에 실패하며 다음 잘못된 파일 작업도 정상 실패, 서버 생존. 기존 테스트 기대값·게이트·매칭은 변경하지 않았다. 새 API 제한 검증 4개와 긴 파일/겹친 작업 검증 1개를 추가했다.

README 그대로 `python -m backend.app`(기본 127.0.0.1:8000) 실행 후 실제 `/health` **HTTP200**, 확인 후 종료. [기동 증거](../../verification/review-b-health.json). [E2E 상세](../../verification/review-b-e2e-proof.json). README에 큐·요청·LAN 접속 제약을 추가했다.

완료 기준 1 서버 기동, 4 진행/오류, 5 재분석 없는 보정, 6 마디 길이, 7 한 명령 게이트 표, 8 사용자 접속 문서는 확인했다. 기준2/3의 API 경로는 이번 실제 E2E PASS이며 브라우저 표시는 선행 Chrome 증거를 검토했다(이번 직접 UI 재검증 아님). iPhone/iPad Safari 업로드·녹음·인쇄·방화벽/인증서 신뢰는 사용자 실기기 확인이 남아 있다. G1/G2/G5/G6 PASS, G3/G4/G7 기존 FAIL 유지.

잔여 우려: 로그인/사용자별 격리·디스크 할당량·자동 삭제 없음, 작업 ID를 아는 신뢰 LAN 사용자는 결과/보정 접근 가능. 요청 길이 제한은 전송 속도/동시 연결 제한을 대신하지 않으므로 공용 인터넷 노출 금지. 정적 기보 glyph 범례 fixture는 실제 채보 정확도를 검증하지 않는다. 새 환경 전체 재설치는 기존 drumscribe 환경 보호를 위해 미실행이며 잠금파일/준비 명령을 정적으로 검토했다. ADTOF 등 후속 조사 패키지는 주력 의존성을 교체하지 않는다.

A 기록의 첫 커밋에서 PowerShell→Python stdin 인코딩 때문에 추가한 한국어 문단이 물음표로 변했다. UTF-8 파일 기반 작성으로 바로잡았으며 보호 지시서와 선행 결과는 유지했다.




### B. 정확도 원인 조사 — 측정 전용

사전 고정 프로토콜 `67aeded` → 공개 API 28곡 측정 → upstream 평가/추론 음량 처리 차이를 확인하고 정규화 비교를 `a3b2392`로 추가 선커밋 → 변형 측정. 두 프로토콜은 원본을 보존했다. 주력 tau-0.8·모든 게이트·±50ms·일대일 매칭·정답/곡 목록은 변경하지 않았다.

모든 추론은 RTX 4070 Ti CUDA에서 한 번에 한 프로세스로 실행했다. Python은 기존 drumscribe 환경, source sys.path 로딩만 사용하며 새 전역/환경 패키지 설치는 없다. 밴드는 기존 고정 htdemucs 분리 출력(원시 cache의 source)과 그 SHA256을 검증해 모든 채보기에 동일하게 제공했다. 정답 stem을 사용하지 않았다. 공개 API의 MIDI 저장 전 raw decode를 캡처해 MIDI tick 반올림이 게이트 매칭에 영향을 주지 않게 했다. ADTOF도 공식 return_activations와 기본 PeakPicker에서 나온 원시 100 fps onset을 사용했다.

#### 한 표 비교

| 구성 | 드럼 3종 F1 | 밴드 3종 F1 | 드럼 5종 F1 | 밴드 5종 F1 | 선택 / 검증 3종 F1 |
|---|---:|---:|---:|---:|---:|
| baseline | 0.584036 | 0.618014 | 0.536989 | 0.559866 | 0.602871 / 0.590652 |
| public08 | 0.584036 | 0.618014 | 0.536989 | 0.559866 | 0.602871 / 0.590652 |
| length1024 | 0.584724 | 0.620139 | 0.537686 | 0.561798 | 0.604526 / 0.591350 |
| batch1 | 0.584036 | 0.618014 | 0.536989 | 0.559866 | 0.602871 / 0.590652 |
| tau04 | 0.552932 | 0.590733 | 0.542575 | 0.556159 | 0.572159 / 0.563184 |
| tau06 | 0.522753 | 0.628058 | 0.519108 | 0.591201 | 0.579771 / 0.545819 |
| peak08 | 0.694426 | 0.650034 | 0.661482 | 0.591355 | 0.677478 / 0.676385 |
| adtof | 0.705250 | 0.755803 | 0.722855 | 0.736542 | 0.695285 / 0.765670 |
| hybrid | 0.705250 | 0.755803 | 0.649437 | 0.683161 | 0.695285 / 0.765670 |

baseline=기존 raw cache, public08=공개 파일 API, length1024=토큰 한도만 1024, batch1=배치만 1, tau04/06=공개 다른 학습 변형, peak08=upstream 평가 코드와 같은 전체 음원 peak 정규화, hybrid=계산한 결합이다. tau는 학습 데이터 유사도 설정이며 검출 임계값을 내린 실험이 아니다.

공통 5종은 기보 대상 kick/snare/hat/tom/cymbal family이며 대응은 review-b-protocol.json에 선고정했다. 3종 게이트의 범위는 기존 그대로다. ADTOF의 대표 MIDI pitch 47·42·49는 각각 탐·하이햇·심벌 family를 뜻하며 개별 mid tom·closed hat·crash 정답을 맞혔다고 보지 않는다. ADTOF의 G7은 미지원 FAIL이다.

#### 공개 경로와 입력·chunk 점검

| 세트 | raw 이벤트 정확 일치 | chunk | EOS 없는 512 한도 도달 | 준비 파형 최대 절대차 |
|---|---:|---:|---:|---:|
| drums_only | 20/20 | 322 | 79 (24.53%) | 0 |
| band_mix | 8/8 | 265 | 39 (14.72%) | 2.38418579e-07 |

전 곡의 공개 API 전처리·raw 예측 fingerprint와 기존 fingerprint가 일치한다. 비공개 메서드를 부르는 우리 wrapper의 별도 통합 버그는 확인되지 않았다. 원본 E-GMD는 44.1 kHz mono, 밴드 분리 출력은 44.1 kHz stereo이며 모델은 24 kHz mono, 2.56초 비중첩 chunk, 마지막 zero padding, 기본 batch8/max_length512이다. 드럼은 준비 파형 차이0, 밴드는 resample/mono 순서에 따른 부동소수 오차만 있고 raw 이벤트 차이는 없다. 공개 API에는 음량 정규화가 없다. upstream 평가 Dataset은 resample 뒤 `audio / abs(audio).max()`를 사용한다. 이 차이는 측정 조건 차이이며 명백한 우리 wrapper 오류로 단정해 주력을 바꾸지 않았다.

| 세트/설정 | chunk 한도 도달 | 한도 chunk의 decoded / unique 노트 | 한도 chunk 마지막 onset 평균(s) | 채보+입력진단 소요(s) |
|---|---:|---:|---:|---:|
| drums_only/public08 | 79/322 | 11852 / 미캡처 | 0.821 | 175.325 |
| band_mix/public08 | 39/265 | 4647 / 미캡처 | 0.736 | 99.746 |
| drums_only/length1024 | 73/322 | 20403 / 401 | 0.772 | 659.297 |
| band_mix/length1024 | 38/265 | 8224 / 232 | 0.744 | 365.978 |
| drums_only/batch1 | 79/322 | 11852 / 470 | 0.821 | 211.544 |
| band_mix/batch1 | 39/265 | 4647 / 239 | 0.736 | 113.751 |
| drums_only/tau04 | 43/322 | 7310 / 231 | 0.733 | 139.766 |
| band_mix/tau04 | 22/265 | 3349 / 115 | 0.790 | 90.723 |
| drums_only/tau06 | 23/322 | 3041 / 85 | 0.527 | 94.305 |
| band_mix/tau06 | 5/265 | 390 / 39 | 0.694 | 37.781 |
| drums_only/peak08 | 50/322 | 6502 / 342 | 0.771 | 142.089 |
| band_mix/peak08 | 37/265 | 4543 / 254 | 0.755 | 98.274 |

한도에 도달한 일부 chunk에서는 같은 (시각, pitch, velocity) 토큰이 반복된다. length1024의 마지막 24개 토큰과 고유 노트 개수 예시는 review-b.json sampling에 보존했다. 전체 곡 뒤쪽의 일괄 잘림과 달리, 특정 chunk 내부에서 진행을 멈추는 양상이다. 시간 증가는 이 GPU·배치·진단 부가 작업 조건의 측정이며 다른 API의 순수 처리속도 비교로 일반화하지 않는다.

#### 라이드와 밀도·경계 진단

라이드 정답 686회는 Roland 51=593, 53(벨)=82, 59=11이다. 고정 upstream의 GM 51/53/59→reduced48 및 ADT_PITCH[48]=ride가 일치한다. 학습 vocabulary는 bow/edge/벨을 개별 클래스로 두지 않고 ride 하나로 묶는다. 현재 모델의 reduced48 출력은 2회뿐이다. 아래 혼동은 동일 클래스 매칭을 먼저 예약하고 남은 교차 클래스만 ±50ms로 연결한 진단이며, 동시 타격에서 인과적 음원 식별은 불가능하다. 게이트 TP를 늘리지 않는다.

| 라이드 정답→예측 | 타격 수 |
|---|---:|
| closed_hat | 66 |
| open_hat | 12 |
| no_prediction | 537 |
| kick | 20 |
| side_stick | 2 |
| snare | 5 |
| crash | 8 |
| other | 29 |
| tom | 1 |
| pedal_hat | 4 |
| ride | 2 |

| 세트 | 조건 | 정답 / 같은 세부 클래스 TP | 재현율 |
|---|---|---:|---:|
| drums_only | boundary_50ms | 241 / 106 | 0.439834 |
| drums_only | density_ge5 | 5393 / 1777 | 0.329501 |
| drums_only | velocity_2 | 1524 / 622 | 0.408136 |
| drums_only | eos_chunk | 4330 / 2000 | 0.461894 |
| drums_only | velocity_1 | 2201 / 711 | 0.323035 |
| drums_only | interior | 5893 / 2130 | 0.361446 |
| drums_only | velocity_0 | 955 / 36 | 0.037696 |
| drums_only | velocity_3 | 1454 / 867 | 0.596286 |
| drums_only | capped_chunk | 1804 / 236 | 0.130820 |
| drums_only | density_lt5 | 741 / 459 | 0.619433 |
| drums_only | ride_pitch_51 | 593 / 1 | 0.001686 |
| drums_only | ride_kit_West Coast (FUNK) | 127 / 0 | 0.000000 |
| drums_only | ride_eos | 387 / 2 | 0.005168 |
| drums_only | ride_capped | 299 / 0 | 0.000000 |
| drums_only | ride_pitch_53 | 82 / 1 | 0.012195 |
| drums_only | ride_pitch_59 | 11 / 0 | 0.000000 |
| drums_only | ride_kit_Acoustic Kit | 356 / 0 | 0.000000 |
| drums_only | ride_kit_Rockin Gate (80s) | 144 / 0 | 0.000000 |
| drums_only | ride_kit_Pop-Rock (Studio) | 59 / 2 | 0.033898 |
| band_mix | boundary_50ms | 174 / 80 | 0.459770 |
| band_mix | density_ge5 | 4212 / 1524 | 0.361823 |
| band_mix | velocity_2 | 1064 / 443 | 0.416353 |
| band_mix | eos_chunk | 3398 / 1501 | 0.441730 |
| band_mix | velocity_1 | 1730 / 571 | 0.330058 |
| band_mix | interior | 4273 / 1583 | 0.370466 |
| band_mix | velocity_0 | 759 / 63 | 0.083004 |
| band_mix | velocity_3 | 894 / 586 | 0.655481 |
| band_mix | capped_chunk | 1049 / 162 | 0.154433 |
| band_mix | density_lt5 | 235 / 139 | 0.591489 |
| band_mix | ride_pitch_51 | 582 / 3 | 0.005155 |
| band_mix | ride_kit_GeneralUser program 0 | 271 / 2 | 0.007380 |
| band_mix | ride_eos | 431 / 7 | 0.016241 |
| band_mix | ride_capped | 237 / 3 | 0.012658 |
| band_mix | ride_pitch_53 | 77 / 7 | 0.090909 |
| band_mix | ride_pitch_59 | 9 / 0 | 0.000000 |
| band_mix | ride_kit_GeneralUser program 16 | 356 / 7 | 0.019663 |
| band_mix | ride_kit_GeneralUser program 8 | 41 / 1 | 0.024390 |

위 진단의 밀도는 정답 모든 악기의 정수 1초 구간 타격 수, 경계는 2.56초 경계에서 50ms 이내, velocity_0/1/2/3은 0–31/32–63/64–95/96–127이다. 같은 세부 클래스 일대일 TP로 재현율을 집계하므로 앞선 클래스 무관 검출률과 직접 혼용하지 않는다. capped_chunk는 공개08에서 한도에 도달한 chunk이다. 상관은 원인 확정과 구분한다. 파형·학습 one-shot 원본의 라벨 정확도를 직접 감사하지 않았으므로 나머지 음색/도메인 차이는 가설로 남긴다.

#### 클래스·세부 악기와 고정 검증 절반

| 구성 | 세트 | 킥 F1 | 스네어 F1 | 하이햇 F1 | 크래시 | 라이드 | 오픈 HH | 클로즈 HH | 탐 | 3종 게이트 / G7 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| baseline | drums_only | 0.732298 | 0.530416 | 0.501382 | 0.348837 | 0.005814 | 0.528846 | 0.430835 | 0.413502 | FAIL / FAIL |
| baseline | band_mix | 0.732143 | 0.656811 | 0.512346 | 0.674419 | 0.029412 | 0.404908 | 0.474676 | 0.645503 | FAIL / 보고 전용 |
| public08 | drums_only | 0.732298 | 0.530416 | 0.501382 | 0.348837 | 0.005814 | 0.528846 | 0.430835 | 0.413502 | FAIL / FAIL |
| public08 | band_mix | 0.732143 | 0.656811 | 0.512346 | 0.674419 | 0.029412 | 0.404908 | 0.474676 | 0.645503 | FAIL / 보고 전용 |
| length1024 | drums_only | 0.732479 | 0.530773 | 0.502451 | 0.344828 | 0.005814 | 0.523810 | 0.430769 | 0.413502 | FAIL / FAIL |
| length1024 | band_mix | 0.735113 | 0.659653 | 0.513001 | 0.674419 | 0.029412 | 0.404908 | 0.474397 | 0.645503 | FAIL / 보고 전용 |
| batch1 | drums_only | 0.732298 | 0.530416 | 0.501382 | 0.348837 | 0.005814 | 0.528846 | 0.430835 | 0.413502 | FAIL / FAIL |
| batch1 | band_mix | 0.732143 | 0.656811 | 0.512346 | 0.674419 | 0.029412 | 0.404908 | 0.474676 | 0.645503 | FAIL / 보고 전용 |
| tau04 | drums_only | 0.748048 | 0.527814 | 0.412043 | 0.387755 | 0.406889 | 0.481928 | 0.305328 | 0.564885 | FAIL / FAIL |
| tau04 | band_mix | 0.733612 | 0.668421 | 0.421507 | 0.592593 | 0.244949 | 0.250000 | 0.404997 | 0.742081 | FAIL / 보고 전용 |
| tau06 | drums_only | 0.728625 | 0.595902 | 0.217223 | 0.305882 | 0.450648 | 0.488506 | 0.174713 | 0.642066 | FAIL / FAIL |
| tau06 | band_mix | 0.784288 | 0.705455 | 0.439962 | 0.606742 | 0.248101 | 0.259459 | 0.467742 | 0.752381 | FAIL / 보고 전용 |
| peak08 | drums_only | 0.815350 | 0.654098 | 0.638939 | 0.413793 | 0.259446 | 0.526559 | 0.566782 | 0.666667 | FAIL / FAIL |
| peak08 | band_mix | 0.755198 | 0.670157 | 0.570379 | 0.595745 | 0.043478 | 0.402439 | 0.527496 | 0.666667 | FAIL / 보고 전용 |
| adtof | drums_only | 0.796008 | 0.676518 | 0.665647 | 미지원 | 미지원 | 미지원 | 미지원 | 미지원 | FAIL / UNSUPPORTED_FAIL |
| adtof | band_mix | 0.795625 | 0.736954 | 0.747569 | 미지원 | 미지원 | 미지원 | 미지원 | 미지원 | PASS / 보고 전용 |
| hybrid | drums_only | 0.796008 | 0.676518 | 0.665647 | 0.348837 | 0.005814 | 0.594444 | 0.691205 | 0.413502 | FAIL / FAIL |
| hybrid | band_mix | 0.795625 | 0.736954 | 0.747569 | 0.674419 | 0.029412 | 0.382979 | 0.749776 | 0.645503 | PASS / 보고 전용 |

분할은 `SHA256(performance UTF-8)` 정수의 짝수=선택, 홀수=검증이다. 드럼 11/9곡, 밴드 4/4곡이며 같은 연주의 드럼·밴드는 같은 쪽이다(고유 연주 11/9개). 선택은 전체 후보의 **선택 절반 3종 micro-F1** 하나로만, 동률은 선고정 후보 순서로 결정했다. 검증 절반에서 후보/임계값을 다시 고르지 않았다. 작은 기존 평가 세트 내부 분할이며 독립 외부 데이터의 일반화 증명은 아니다.

선택된 ADT 설정은 **peak08**. 선택 절반 F1=0.677478, 검증 절반 F1=0.676385. 기존 검증 F1=0.590652.

| 세트 | 기존 검증 3종 F1 | 선택 설정 검증 3종 F1 | 차이 |
|---|---:|---:|---:|
| drums_only | 0.538312 | 0.670697 | +0.132385 |
| band_mix | 0.653427 | 0.683704 | +0.030277 |

#### 결합 가능성·권고와 사용자 결정

hybrid는 저장된 예측을 이용한 계산만 했다. 기본 검출은 ADTOF의 kick/snare/hat, tom/cymbal은 기존 ADT 유지. ADTOF snare/hat 시각마다 ±50ms 안의 가장 가까운 ADT 같은 family subclass를 복사하고, 없으면 snare/closed_hat으로 고정했다. 정답을 subclass 선택에 사용하지 않았고 시각을 정답으로 옮기거나 일치 허용을 늘리지 않았다. 제품 경로에 결합을 구현하지 않았다.

- baseline: 검증 3종 micro=0.590652, 5종 micro=0.538084.

- peak08: 검증 3종 micro=0.676385, 5종 micro=0.631239.

- adtof: 검증 3종 micro=0.765670, 5종 micro=0.749384.

- hybrid: 검증 3종 micro=0.765670, 5종 micro=0.698877.


**권고 1 — 다음 승인 작업의 첫 개선은 전체 음원 peak 정규화.** 기존 26종/CC BY-SA 주력을 유지하는 후보 중 선택 절반에서 고른 peak08는 드럼/밴드 전체 3종 F1을 0.584036/0.618014에서 0.694426/0.650034로 높인다. 검증 pooled F1 증가도 +0.085733여서 단순 선택 절반 이득에 그치지 않는다. 다만 G3/G4/G7은 여전히 FAIL이며, 이것만으로 완료 기준을 충족한다고 권하지 않는다. 이번에는 채택하지 않았다.

**권고 2 — 토큰 한도 확대·배치 변경·tau 일괄 교체는 우선하지 않음.** 1024는 드럼/밴드 F1 증가가 +0.000688/+0.002125에 그치고 약 275.1→1025.3초로 느려졌다. batch1은 F1이 같고 약325.3초였다. tau0.4/0.6은 드럼 라이드 F1 0.406889/0.450648로 개선하나 기본 3종 F1 0.552932/0.522753로 악화하고 검증 pooled F1도 기존보다 낮다. 따라서 단순 주력 교체는 권하지 않는다. 반복 디코딩·음색 차이의 후속 개선은 별도 설계가 필요하다.

**권고 3 — ADTOF는 비상업 5종 경로의 별도 선택지.** 드럼/밴드 3종 F1 0.705250/0.755803, G4의 클래스/곡평균 조건까지 실험상 PASS이나 G3는 FAIL이고 G7은 미지원이다. 고정 결합은 기본3종 이득을 그대로 유지하고 closed-HH F1을 드럼0.691205/밴드0.749776로 높이지만, 5종 F1은 ADTOF 단독0.722855/0.736542보다 낮은0.649437/0.683161이다. 세부 분류가 더해졌다는 이유로 정확도가 더 좋아졌다고 채택하지 않는다. 상업 용도 및 라이선스 명확화가 필요한 상황에서는 선택하지 않는다.


권고의 채택 여부·기존 정확도 미달 수용·약한 타격 처리 정책은 사용자 결정이다. 모든 실제 게이트는 전체 타격 기준이고 velocity 하한을 적용하지 않았다. 모델/설정 변경은 다음 승인된 작업에서만 수행한다. ADTOF 활용은 CC BY-NC-SA 4.0 비상업 제약 및 포트 자체 코드 라이선스 명확화가 필요하며, 5종만으로 G7 세부 구분을 충족하지 못한다. 방화벽·인증서·iOS Safari·실프린터 검증도 사용자 확인으로 남긴다.

#### 재현·보호 증거

비교 명령: `python scripts/review_b_run.py` (모든 비교를 순차 실행, 완료 raw cache가 있으면 해시 검증 후 재사용), `python scripts/review_b_report.py`, `python scripts/review_b_verify.py`. 최초 실행은 original runner의 public08/length1024/batch1/tau04/tau06/adtof 순서 뒤 peak08을 별도 순차 실행했다. public08의 최초 PowerShell stderr 리다이렉션은 warning을 NativeCommandError로 감싸 종료1을 표시했으나 28개 결과는 모두 생성됐고, subprocess runner의 해시 확인 재실행은 정상 종료0이었다(추론 재실행 없음). 준비 단계의 source·weights hashes는 review-b-protocol.json, 각 실행 종료코드·시간은 review-b-commands.json, 최종 CLI/회귀/보호 검사는 review-b-final.json에 있다.

최종 검증 완료: 기존 `evaluation.run` 3개 CLI를 cache-only로 재실행해 G3 0.584036/G4 0.618014/G7 FAIL 종료1을 확인했다. B 뒤 매칭·매핑·고정 자산·기보 회귀 **17 passed, 1.09s**, report의 기존 TP/FP/FN·클래스·G7 수치 완전 일치 assertion도 PASS다. A의 전체29 테스트·실제 E2E/health 증거와 이 선택 회귀 검사를 구분한다. ADT 주력 가중치 실제 SHA256, ADTOF strict CPU weight 키·shape 검사도 PASS다. instruction 원문, frozen manifests/references, 원래 PROTOCOL, matching 코드, production transcriber/runtime/model configs를 FIX-A 기준과 비교해 불변을 확인했고, Python 구문·git diff --check·보호 아티팩트/비밀 패턴 검사도 모두 PASS다. 음원·모델·MIDI·업로드·개인키·토큰을 커밋하지 않았다. `main` 직접 변경·PR 생성·병합은 없다.

작업 도중 외부에서 추가된 미추적 `docs/ai/ROADMAP.md`는 수정·스테이징·커밋하지 않고 보존했다. 한국어 보고는 PowerShell stdin을 경유하지 않고 UTF-8 파일에서 작성·검사했다.

출처: [고정 ADT 공개 API](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/adt_transcriber.py), [평가 입력 처리](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/data_modules/eval_dataset.py), [학습 instrument mapping](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/utils/mapping_utils.py), [공개 변형](https://huggingface.co/Pierfrancesco/adt-str), [ADTOF 포트](https://github.com/xavriley/ADTOF-pytorch/tree/85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9), [ADTOF 원 라이선스](https://github.com/MZehren/ADTOF).

## FIX-C

2026-11-16. **G3·G4·G7 미달을 초안으로 수용, 2026-11-16**. 약한 타격을 모두 포함한다. 정확도 개선은 다음 회차의 필수 작업이다. PR은 생성하지 않았고 main 병합도 하지 않았다.

| 게이트 | 최종 판정 | 최종 수치·증거 |
|---|---|---|
| G1 | PASS | 38 passed in 28.16s |
| G2 | PASS | 실서버 curl /health HTTP 200 |
| G3 | FAIL | 20곡·5키트, micro-F1 0.694426; 킥/스네어/햇 0.815350 / 0.654098 / 0.638939; 곡평균 0.703460 |
| G4 | FAIL | 고정 합성 밴드 8곡, micro-F1 0.650034; 킥/스네어/햇 0.755198 / 0.670157 / 0.570379; 곡평균 0.670905 |
| G5 | PASS | 정규화 예측으로 재생성한 28곡의 마디 길이 오류 0건; 8 passed in 0.15s |
| G6 | PASS | 4 passed in 27.02s; 실제 모델 드럼 WAV·밴드 MP3 2/2 업로드→MusicXML, 보정 후 원시 해시 불변 |
| G7 | FAIL | 크래시/라이드/오픈햇/클로즈햇/탐 F1 0.413793 / 0.259446 / 0.526559 / 0.566782 / 0.666667; 각 정답 ≥30 |

기준은 G3 0.85/클래스 0.75/곡평균 0.80, G4 0.75/0.65/0.70, G7 각 0.60 그대로다. 양자화 전 원시 onset, 같은 클래스, ±50ms 일대일 매칭과 평가 목록·정답은 불변이다.

### 정규화 전후

모노 평균 → 모델 24kHz 리샘플 → 전체 클립 절대 peak=1 정규화를 드럼 입력과 Demucs 분리 stem 모두에 기본 적용했다. peak < 1e-5이면 증폭하지 않으며 무음·빈 입력·비유한 값·상대 강약 보존·모델 입력·캐시 격리 회귀를 추가했다. 약한 타격을 제거하거나 구간별 문턱값을 조절하지 않았다.

| 평가 세트 | 전 micro-F1 | 후 micro-F1 | 전 곡평균 | 후 곡평균 |
|---|---:|---:|---:|---:|
| drums_only | 0.584036 | 0.694426 | 0.574039 | 0.703460 |
| band_mix | 0.618014 | 0.650034 | 0.625509 | 0.670905 |

REVIEW-B peak08의 원시 예측과 이번 제품 경로 예측을 onset·pitch·velocity로 비교한 완전 일치 곡 수: drums_only 20/20, band_mix 8/8.

전처리 전체 설정(정규화 방식·하한·모노·리샘플·버전)과 모델/variant의 SHA256을 캐시 디렉터리 키에 넣고 캐시 내부 설정도 확인한다. 기존 무정규화 캐시는 보존하고 신규 예측을 별도 생성했다. 기보 생성과 전곡 정합성 테스트도 동일 캐시를 참조한다.

### 세기 구간별 검출률

REVIEW-B와 같은 세부 악기 묶음(라이드 벨→라이드, 탐 묶음)을 사용한다. 전체 정답과 예측을 먼저 일대일 매칭한 뒤 **정답 MIDI velocity**로 나누었다. 모든 악기를 포함한 검출률이며 G3의 3종 recall과 구별한다. 구간마다 재매칭하지 않아 예측을 중복 사용하지 않는다.

| 세기 | 드럼 전 TP/정답 (recall) | 드럼 후 TP/정답 (recall) | 밴드 전 TP/정답 (recall) | 밴드 후 TP/정답 (recall) |
|---|---:|---:|---:|---:|
| 0~31 | 36/955 (3.77%) | 140/955 (14.66%) | 63/759 (8.30%) | 84/759 (11.07%) |
| 32~63 | 711/2201 (32.30%) | 1081/2201 (49.11%) | 571/1730 (33.01%) | 630/1730 (36.42%) |
| 64~95 | 622/1524 (40.81%) | 851/1524 (55.84%) | 443/1064 (41.64%) | 482/1064 (45.30%) |
| 96~127 | 867/1454 (59.63%) | 994/1454 (68.36%) | 586/894 (65.55%) | 611/894 (68.34%) |

정규화 전 구간별 TP·정답·recall은 REVIEW-B JSON과 전부 일치한다. ROADMAP의 "세기 32 미만 검출률 32%" 요약과는 차이가 있다: 실제 0~31은 드럼 3.77%, 32~63이 32.30%였다. ROADMAP은 요청대로 원문을 보존했으며 이 표의 재검증 수치를 기준으로 보고한다.

### 세부 악기

| 악기 | 드럼 전 F1 | 드럼 후 F1 | 정답 수 | 밴드 후 F1 (보고용) |
|---|---:|---:|---:|---:|
| crash | 0.348837 | 0.413793 | 46 | 0.595745 |
| ride | 0.005814 | 0.259446 | 686 | 0.043478 |
| open_hat | 0.528846 | 0.526559 | 238 | 0.402439 |
| closed_hat | 0.430835 | 0.566782 | 1550 | 0.527496 |
| tom | 0.413502 | 0.666667 | 165 | 0.666667 |
| high_tom (보고용) | 0.208333 | 0.127660 | 81 | 0.036364 |
| mid_tom (보고용) | 0.303030 | 0.378378 | 18 | 0.153846 |
| floor_tom (보고용) | 0.277778 | 0.554217 | 66 | 0.537037 |

### 디자인 merge·브라우저 검증

- `origin/feat/round-02-design`의 `91092a1`을 merge commit `41ab599`로 통합했다. 충돌 **0건**, 프런트 HTML·CSS·JS는 디자인 커밋과 동일하다. 별도 프런트 동작 수정 **없음**. 기존 API 보안·오류 처리도 유지했다.
- `scripts/browser_smoke.py`의 음원 종류 선택자를 radio로, 상태 문구와 결과 화면 조건을 새 화면에 맞췄다. 기존 14종 기보 fixture·인쇄 CSS·스크롤·JS 예외 검증은 유지하고, 실제 밴드 MP3/양 경로 정규화/보정 revision 검증을 추가했다.
- 첫 브라우저 검증은 고정 8765 포트 충돌로 서버 기동 실패했다. 테스트 하네스만 로컬 가용 포트를 할당하도록 고친 뒤 재실행 PASS. 시스템/다른 프로세스 변경 없음.
- 실제 HTTP 서버와 Chrome에서 고정 세트 첫 ≥10초 드럼 WAV 1곡 및 밴드 MP3 1곡의 업로드→악보 SVG→BPM 98·첫 박 0.25초 보정→인쇄 버튼 호출·인쇄 CSS를 확인했다. 양쪽 보정 revision 1→2, 원시 채보 SHA256 불변. 데스크톱 1280px/모바일 375px 모두 확인, JS 예외 0건.
- [드럼 데스크톱](screens/fix-c-drums-desktop.png), [드럼 375px](screens/fix-c-drums-mobile-375.png), [밴드 데스크톱](screens/fix-c-band-desktop.png), [밴드 375px](screens/fix-c-band-mobile-375.png), [드럼 인쇄 CSS](screens/fix-c-drums-print.png), [밴드 인쇄 CSS](screens/fix-c-band-print.png). PNG 10개를 커밋한다. 인쇄 버튼은 window.print 호출을 계측했으며 실제 프린터 출력은 미검증이다.

### 명령·증거·남은 우려

- 실행: `python -m evaluation.run --set drums_only`, `--set drums_only --detail`, `--set band_mix`; 각 `python scripts/render_evaluation.py drums_only/band_mix`; `pytest -q`, `pytest -q tests/test_notation.py`, `pytest -q tests/test_e2e.py`; `python scripts/browser_smoke.py`와 실제 `curl.exe /health`. CLI는 전체 정확도 FAIL이면 exit 1을 그대로 유지했다.
- GPU 평가·모델 브라우저 검증·기보용 박자 추적·전체 테스트는 순차 실행했다. [명령·시간](../../verification/fix-c-commands.json), [실제 브라우저 증거](../../verification/fix-c-browser-proof.json), [실모델 E2E](../../verification/fix-c-e2e-proof.json), [최종 수치·정규화 비교](../../verification/fix-c-final.json), [보호 검사](../../verification/fix-c-protections.json).
- `7258809`에서 FIX-C 지시서와 ROADMAP을 변경 없이 먼저 커밋했다. 보호 지시서·ROADMAP·평가 데이터·원본 매칭/게이트 기준·모델 가중치 해시를 재확인했다. 디자인 worktree는 접근·삭제하지 않았다.
- 라이드는 여전히 취약하고 약한 타격 누락도 남는다. 일부 곡은 전체 음량 정규화로 좋아지지 않거나 악화할 수 있다. 세트 평균 개선을 개별 곡 보장으로 해석하지 않는다. 밴드는 승인된 합성 fallback 8곡이며 실제 밴드 일반화는 미확인이다.
- iPhone/iPad Safari 실기기 녹음·업로드·최종 표시, 인증서 신뢰·방화벽, 실제 프린터는 사용자 확인이 남는다. 모델 학습·문턱값 변경·평가곡 재선정은 수행하지 않았다.
