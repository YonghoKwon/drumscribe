# drumscribe

### 새 화면 사용하기

PC 서버의 `/app/`에서 **연습**, **악보**, **기록**을 엽니다. 이 브랜치의 화면을 직접 만들 때는 Node 22에서 `npm ci`, `npm run build`를 실행한 뒤 PC 서버를 시작합니다. 현재 브랜치를 시험할 때는 아래의 main용 설치 명령을 실행하지 마세요.

- **연습**에서 악보와 마디를 고르고 마이크나 녹음 파일로 점검합니다. 준비 한 마디 뒤에 연주하고 **끝내기**를 누릅니다. 연주 녹음은 페이지를 떠나기 전에 저장하세요. **PC로 보내 정밀 점검**을 누른 뒤 결과를 열 수 있습니다.
- **악보 → 악보 더하기**에서 PDF를 올리거나 음원을 채보합니다. PDF는 원본과 마디를 대조하고 저장한 뒤 확정합니다. 고급 편집과 버전 관리 등에는 기존 도구 링크가 있습니다.
- **기록**에서 결과와 추천 마디를 확인합니다. 반복 버튼은 해당 마디에서 준비 박과 함께 마이크를 시작합니다. **연습 → 악보 없이 박자만**은 녹음을 PC에서 분석하며 최근 녹음 5개를 보관합니다.

### PC에서 새 연습 화면 설치·갱신

main의 GitHub Pages 배포가 끝나면 저장소 루트에서 Python 3.12로 `python scripts/get_app.py`를 실행하세요. Node 설치 없이 화면 파일을 받습니다. 기존 `dist/`는 교체되므로 개인 파일을 넣지 마세요. 아래 실행 방법으로 서버를 다시 시작하고 <http://127.0.0.1:8000/app/>을 여세요.

### PDF 악보로 연주 점검 (ROUND-07)

처음 화면의 **PDF 악보 올리기**에서 PDF를 올립니다. 같은 마디의 원본과 가져온 악보를 나란히 보고, 확인 필요 마디부터 대조하세요. 악기별 16분 격자를 눌러 수정하고 저장·이력 되돌리기·BPM/박자표 변경·마디 추가/삭제를 할 수 있습니다. **이 악보로 연습하기**로 확정하면 기준 목록에 **PDF 악보**로 나옵니다. 기존 앱이 만든 악보도 같은 목록에서 고를 수 있습니다.

**기준 악보로 연주 점검**에서 시작 마디와 첫 타격/한 마디 카운트인을 고르고, 녹음 파일을 실제 속도로 재생하거나 PC localhost 마이크로 연주합니다. 현재 BPM·악보 BPM과 맞음/빠름/늦음/안 침 표시가 바로 나옵니다. 영상에 로고·카운트가 있으면 파일 시작 위치(초)를 정해 주세요. 끝나면 전체 녹음을 기존 정밀 점검에 보내 악기까지 보는 최종 결과로 바꿉니다. 파일 실시간 표시는 브라우저에서 처리하며, 정밀 점검에 올릴 때 서버를 사용합니다.

현재 자동 가져오기는 MuseScore의 읽을 수 있는 음악 글리프가 남은 벡터 PDF를 대상으로 합니다. 스캔이나 글자를 윤곽선으로 바꾼 PDF는 명확히 거절합니다. 복잡한 기호·붙임줄·길이가 맞지 않는 마디는 확인 필요로 남을 수 있습니다. 실시간은 시험 기능이며 정확도 게이트에 FAIL이 있습니다. 상세 한계와 수치는 [ROUND-07 결과](docs/ai/results/ROUND-07.md)를 확인하세요. 아이폰 HTTP 마이크는 지원되지 않으며 녹음 파일 입력을 사용할 수 있습니다. 이번 작업에서 방화벽·인증서 설정을 바꾸지 않습니다.

격리 검증 서버: `python scripts/isolated_server.py --port 8767 --job-root var/qa/round07/manual` 후 `http://127.0.0.1:8767/`로 접속합니다. 이 작업은 main 폴더의 사용자 8000 서버를 재시작하지 않습니다. 새 PDF·녹음·수정 이력은 해당 worktree의 `var/`에만 저장하며 Git에 넣지 않습니다.

파일 업로드 또는 브라우저 녹음 → 드럼 분리(기본 적용) → 세부 악기 채보 → 4/4·16분 격자 → MusicXML 악보를 만드는 로컬 웹앱입니다. Python 3.12 전용 conda 환경을 사용하고, Node/npm 및 유료 AI API는 사용하지 않습니다.

**자동 채보는 연주와 비교해 고쳐 쓰는 초안입니다.** 고정 드럼 전용20곡 micro-F1은 **0.754614**, 합성 밴드8곡은 **0.737640**입니다. G3·G4·G7·G8 목표에는 못 미칩니다. 라이드·약한 타격·개별 탐과 실제 곡 킥이 취약합니다. 약한 타격도 모두 평가했습니다. [ROUND-03 결과](docs/ai/results/ROUND-03.md), [ROUND-02 및 FIX 결과](docs/ai/results/ROUND-02.md), [평가 프로토콜](evaluation/PROTOCOL.md)을 확인하세요.

## 박자 점검 (ROUND-B1)

**박자 점검** 탭에서 두 가지 중 하나를 고릅니다. 시작 시점은 앱이 알아서 찾고, 앞에 하이햇이나 스틱으로 센 소리(1~8번)는 빼고 봅니다.

- **실시간 보기**: 치면서 지금 BPM을 크게 보고 `딱 좋아요`/`조금 빨라요`/`많이 느려요`를 확인합니다. 목표 BPM을 넣고 쓰는 것이 기본입니다. 참고용이며, 잘못 읽을 때가 있습니다.
- **연습하고 분석**: 치는 동안에는 판정을 보여 주지 않습니다. 끝내면 한 줄 결론, 빠르기 지키기·고르게 치기·처음과 끝, BPM 흐름, 흔들린 곳(듣기), 악기별 버릇을 보여 줍니다. 실시간 보기도 끝내면 같은 분석을 합니다. 녹음 파일로도 분석할 수 있습니다.
- **합주·반주와 함께 연주**: 켜면 녹음에서 드럼만 분리한 뒤 분석합니다. 밴드나 반주가 섞인 녹음에 씁니다. 실시간 숫자에는 적용되지 않습니다. 결과에서 반대 방식으로 다시 분석할 수 있습니다.

악보를 고르면 어느 마디부터 어디까지 쳤는지와 마디별 BPM을 더 보여 줍니다. 위치를 확신할 수 없으면(같은 마디가 반복되는 구간만 친 경우 등) 마디 번호 없이 `악보와 맞추지 못해 박자만 분석했어요`라고 씁니다. 이때 **몇 마디부터 쳤나요?**에 시작 마디를 넣고 `이 마디부터로 맞추기`를 누르면 그 마디부터 악보를 따라갑니다(맞지 않으면 그대로 알려 줍니다). 마디가 잘못 잡혔을 때도 같은 칸에서 고칩니다. 박이 절반이나 두 배로 잡히면 `BPM ÷2`/`×2`, 목표와 많이 다르면 `목표 근처로 다시 분석`을 누릅니다.

녹음은 브라우저에만 남고(페이지를 떠나면 사라짐, `녹음 저장` 가능) 서버는 분석이 끝나면 음원을 지웁니다. 연습 기록에는 요약만 남기며 다시 열면 소리 없이 보입니다. 예전 기록은 `이전 방식`으로 표시합니다. 마이크는 https(또는 PC의 localhost)에서만 됩니다. 클릭을 켜면 헤드폰을 쓰세요. 측정 수치와 미달 항목은 [ROUND-B1 결과](docs/ai/results/ROUND-B1.md)에 있습니다.

## 박자 점검 웹 버전 (ROUND-W1)

설치 없이 브라우저에서 쓰는 박자 점검입니다. PC 앱과 같은 React 박자 화면과 분석 코드(`backend/app/practice`, `backend/app/scores`)를 쓰고, 파이썬은 Pyodide로 브라우저 안에서 돌립니다. 녹음과 PDF 악보는 서버로 보내지 않으며 새로고침하면 사라집니다. 합주 드럼 분리, 채보, 악보 편집, 스캔 PDF 읽기는 없습니다.

```bat
npm ci
npm run build:web
python web/serve.py
```

`web/build.py`는 `web/lock.json`에 고정한 파일을 받아 해시를 확인하고 `var/pages`에 사이트를 만듭니다. `web/serve.py`는 <http://127.0.0.1:8840/drumscribe/>로 띄웁니다. 둘 다 표준 라이브러리만 씁니다. main에 반영되면 `.github/workflows/pages.yml`이 빌드해 GitHub Pages에 올립니다(저장소 설정 Pages의 Source를 GitHub Actions로 정해야 합니다). 수치와 한계는 [ROUND-W1 결과](docs/ai/results/ROUND-W1.md)에 있습니다.

## 지금 이 PC에서 실행

Anaconda Prompt에서 저장소로 이동한 후 실행합니다.

```bat
conda activate drumscribe
python -m backend.app
```

서버 실행은 위 `python -m backend.app` 한 줄입니다. PC에서 <http://127.0.0.1:8000>에 접속합니다. 첫 분석은 모델 로딩으로 시간이 더 걸립니다. GPU 작업 큐는 한 번에 하나만 실행합니다. 종료는 Ctrl+C입니다.

1. 드럼 WAV 또는 밴드 MP3/M4A 파일을 고릅니다. 기본으로 드럼을 분리하며, 반주 없는 녹음은 **드럼만 녹음이라 빠르게 분석**을 선택할 수 있습니다.
2. **악보 만들기**를 누르면 디코딩·분리·채보·박자·기보 진행 상태가 나옵니다. 실패 이유도 화면에 표시됩니다.
3. BPM과 **첫 마디 첫 박의 초 단위 시각**을 보정합니다. 음원을 다시 분석하지 않고 저장된 이벤트로 악보만 다시 만듭니다. 박자 예비안은 마디 첫 박을 자동 판별하지 못하므로 직접 확인해야 합니다.
4. MusicXML·원시 onset을 포함한 이벤트 JSON을 다운로드하거나 **인쇄**합니다.
5. 연주 점검 화면의 **드럼 세트** 그림이 악보 재생 위치에 맞춰 칠 악기를 비춥니다. 악보 기준 표시이며 실제 타격 감지가 아니고, 드럼 단추로 끄고 켤 수 있습니다.
6. 악보 듣기와 채보 화면의 겹쳐 듣기는 녹음 파일 없이 합성한 드럼 소리(14개 악기)를 씁니다.

지원 입력: WAV/MP3/M4A/MP4/FLAC/OGG/AAC/WebM, 최대 128 MiB·10분. 브라우저 녹음은 마이크 권한과 보안 컨텍스트가 필요합니다. 실제 iPhone/iPad Safari 녹음·업로드·표시는 사용자 실기기 확인이 남아 있습니다. [아이폰 접속 안내](docs/setup-iphone.md)를 따르세요.

## 새 환경 복원

Windows x64의 **Anaconda Prompt(cmd)** 에서 아래 명령을 실행합니다. 이미 `drumscribe`가 있으면 새 환경 생성 명령은 실행하지 않습니다. 다른 환경이나 시스템 전역 패키지를 바꾸지 않습니다. 캐시·임시 경로는 현재 프로세스에서만 저장소 안으로 지정합니다.

```bat
cd /d C:\Project\drumscribe
mkdir var\tmp var\cache\conda var\cache\pip
set CONDA_PKGS_DIRS=%CD%\var\cache\conda
set PIP_CACHE_DIR=%CD%\var\cache\pip
set TEMP=%CD%\var\tmp
set TMP=%TEMP%
set PYTHONUTF8=1
conda create -n drumscribe --file conda-win-64.lock.txt -y
conda activate drumscribe
python -m pip install -r requirements-lock.txt
python scripts/fetch_models.py
python scripts/fetch_vendor.py
python -m backend.app
```

`conda-win-64.lock.txt`는 Python **3.12.16**, ffmpeg **9.0.2**와 conda 빌드를 고정합니다. `requirements-lock.txt`는 CUDA PyTorch **2.8.0+cu128** 등 설치 버전을 고정합니다. NVIDIA 드라이버 설치·변경은 이 프로젝트가 하지 않습니다. CUDA를 사용할 수 없으면 CPU를 선택하고 작업 JSON에 장치와 실제 처리 시간을 기록합니다.

ADT_STR은 pip 배포본 대신 버전 1.0.0의 소스 번들을 고정 SHA에서 가져와 로드합니다. `docs/model-lock.json`의 Hugging Face revision 및 가중치 SHA256을 검증하며 모델·캐시는 `var/models/`에만 둡니다. 기존 모델 파일의 해시가 다르면 자동 교체하지 않고 오류로 중단합니다. 서버는 런타임 경로만 설정하며 전역 PATH를 변경하지 않습니다.

## 모델·표기와 이번 예비안

- 채보: **adt-str 1.0.0 / setting-tau-0.8**, 26개 reduced pitch 출력. ADTOF는 주력 파이프라인에 사용하지 않습니다. REVIEW-B 조사 비교에서는 ADTOF PyTorch 포트를 측정하며, 해당 코드·가중치는 CC BY-NC-SA 4.0 비상업 조건으로 취급합니다.
- 분리: **demucs 4.1.0 / htdemucs**, shifts=0. 기본 경로에 적용합니다. 드럼 전용 빠른 분석을 직접 선택하면 건너뜁니다.
- 박자: beat-this 1.1.0 `final0` 공식 서버 HTTP 500으로 **librosa 템포 범위 + 드럼 타격 기반 정밀화**를 사용합니다. 추정이 불가능하면 수동 첫 박을 안내합니다.
- 기보: music21 10.5.2의 타악기 MIDI 정의 병합 문제로 **xml.etree MusicXML 직접 생성** 예비안을 사용합니다. 표시는 로컬 **OpenSheetMusicDisplay 2.3.0**입니다.
- 밴드 평가: STAR preview에 실제 mix가 4곡뿐이어서, **공개 샘플로 MIDI 렌더링 + 공개 반주 stem 고정 gain 합성 세트 8곡**으로 대체했습니다. 원 preview 8곡의 결과로 주장하지 않습니다.

킥, 스네어, 림, 클로즈/오픈/페달 하이햇, 스몰/미들/플로어 탐, 크래시, 라이드, 차이나, 스플래시를 표기합니다. **라이드 벨은 모델에서 라이드에 병합되어 개별 구분 미지원**입니다. [26종 대응표](backend/app/notation/MAPPING.md)에 좌표·notehead·미지원 항목을 기록했습니다. 범례는 악보 첫머리에 표시합니다.

원시 onset은 JSON에 그대로 보존합니다. 16분 격자에서 같은 악기·같은 칸에 겹치는 타격은 악보에서 합치고 합친 개수를 표시합니다. 첫 박 앞의 이벤트는 앞쪽 마디를 채워 보존합니다. 표기 집합 밖의 타악기는 JSON에 남기고 악보 생략 개수를 표시합니다. 셋잇단·스윙·고스트 노트·플램의 세부 표기와 실시간 채보는 지원하지 않습니다.

## 평가와 자체 점검

평가 중에는 서버에서 분석 작업을 실행하지 않습니다. GPU 추론·평가와 전체 테스트를 동시에 돌리지 마세요. 고정 곡 목록은 [drums_only.json](evaluation/datasets/drums_only.json), [band_mix.json](evaluation/datasets/band_mix.json)입니다. 추론 전에 커밋했으며 결과에 맞춰 곡을 바꾸지 않았습니다.

새 체크아웃에서 평가 자산을 복원하는 명령입니다. 음원·MIDI·사운드폰트·렌더러는 Git 제외이며 모두 저장소 안에 내려받습니다.

```bat
python scripts/restore_egmd.py --include-v1
python scripts/fetch_renderer.py
python scripts/prepare_band.py
```

FluidSynth는 conda-forge Windows 패키지가 없어 공식 2.6.2 포터블 배포본을 `var/tools/`에서만 실행합니다. GeneralUser GS 2.0.3을 사용하며, 합성의 고정 gain과 선행 지연 31 samples 보정 방법은 평가 프로토콜에 적었습니다.

```bat
python -m evaluation.run --set drums_only
python -m evaluation.run --set band_mix
python -m evaluation.run --set drums_only --detail
python scripts/restore_egmd.py --include-g8
python -m evaluation.g8
python scripts/render_evaluation.py drums_only
python scripts/render_evaluation.py band_mix
pytest -q
pytest -q tests/test_notation.py
pytest -q tests/test_e2e.py
```

평가 명령은 게이트 표를 출력하며 FAIL일 때 종료 코드 1을 반환합니다. manifest·정답이 커밋된 상태인지 먼저 확인합니다. 캐시가 없으면 실제 모델 추론을 실행하고, 있으면 음원 SHA와 모델 버전을 확인해 원시 예측을 재집계합니다. 원시 캐시는 `var/evaluation/` 아래 manifest의 `cache_set` 경로(현재 `drums_only_fix_a`, `band_mix_fix_a`), 버전 관리 집계는 `evaluation/results/`입니다. 새 추론이 필요하면 서버를 끈 상태에서 해당 캐시를 별도로 보관하거나 제거한 뒤 실행하세요. 매칭은 클래스 일치·±50ms·일대일이며 양자화 전 이벤트를 평가합니다.

velocity ≥32 참고 열은 해당 세기 이상의 정답만 세고 예측은 모두 유지합니다. 게이트는 약한 타격을 포함한 모든 정답으로 판정합니다(사용자 결정 2026-11-16). FIX-C 결과에는 0~31·32~63·64~95·96~127 구간별 검출률도 기록합니다. `drums_only_v1` / `band_mix_v1`은 기존 음원·정답 비교군, `*_v1_remapped`는 기존 음원에서 정답 매핑만 수정한 비교군입니다. 전처리 설정별 캐시를 분리하므로 이전 무정규화 예측을 재사용하지 않습니다. `--cache-only`를 붙이면 현재 설정의 캐시가 없을 때 추론하지 않고 중단합니다. 과거 비교군의 무정규화 수치는 보존된 v1 결과 파일을 확인하세요. `restore_egmd.py --include-v1`은 매핑 회귀 테스트에 필요한 기존 MIDI·음원도 복원하며 곡을 다시 선택하지 않습니다.

`tests/test_e2e.py`는 모델을 mock하지 않고 실제 WAV 및 밴드 MP3를 업로드합니다. 테스트 작업은 저장소 안의 임시 폴더에 격리되며 일반 업로드 작업을 수정하지 않습니다.

이 PC의 Chrome에서는 `python scripts/browser_smoke.py`로 실제 드럼 WAV·밴드 MP3의 HTTP 업로드·OSMD 렌더링·보정·375px 화면·인쇄 호출과 CSS를 점검할 수 있습니다. 테스트 프로필과 로그는 `var/qa/`·`var/logs/`에, 스크린샷은 `var/qa/`와 `docs/ai/results/screens/`에 기록하고 테스트 서버는 종료합니다. 실제 iOS Safari나 프린터를 검증하는 명령은 아닙니다. Python websocket-client를 사용하며 Node/npm은 실행하지 않습니다.

## API와 저장 파일

| 경로 | 동작 |
|---|---|
| `GET /health` | 서버 상태, HTTP 200 |
| `POST /api/jobs` | multipart `file`, `mode=auto`(기본), `drums`, `band`; 202 및 작업 ID |
| `GET /api/jobs/{id}` | 상태·단계·진행률·실패 이유·결과 URL |
| `GET /api/jobs/{id}/score.musicxml` | 악보 다운로드 |
| `GET /api/jobs/{id}/events.json` | `raw_events`: 전체 원시 타격, `events`: 기보 구간의 격자 이벤트 |
| `POST /api/jobs/{id}/notation` | JSON `bpm`, `first_beat`; 재채보 없이 표기만 보정 |
| `POST /api/beat-check` | 박자 점검. multipart `file`, `target`(선택, 20~400), `beats_per_bar`, `beat_factor`(0.5/1/2), `count_in`(`auto`/`played`/`count`), `near_target`, `with_band`(기본 거짓; 참이면 드럼만 분리한 소리로 분석), `score_id`(선택), `start_bar`(선택, 사용자가 알려 준 시작 마디), `keep_recording`(기본 참), `recording_id`(보관한 녹음의 번호; `file` 없이 보내면 그 녹음을 다시 분석); 202 `{id, status_url, recording_id}`. 소리를 보관하지 못하면 `recording_id`가 `null`입니다. 작업 대기 한도를 함께 씁니다 |
| `GET /api/beat-check/{id}` | `{id, status, stage, error, result}`. 드럼을 분리하는 동안 `stage`는 `separating`입니다. 결과는 서버 메모리에만 있고 분석용 사본은 `var/tmp/beat-check`에서 분석 뒤 지웁니다 |
| `GET /api/practice-recordings` | 이 PC에 보관한 최근 녹음 5개. `/{id}`는 하나, `/{id}/audio`는 소리, `DELETE /{id}`는 삭제. 파일은 `var/practice-audio`에 있고, 연습 기록을 지우면 함께 지웁니다 |

모델은 `var/models`, 업로드는 `var/uploads`, 작업·원시 이벤트·악보는 `var/jobs`에 남습니다. 서버 재시작 시 완료되지 않은 작업은 실패로 표시하고 다시 업로드하도록 안내합니다. 동시에 업로드·대기·분석 중인 작업은 합계 4개까지이며 초과 요청은 HTTP 429로 거부합니다. 전체 요청 본문은 128 MiB + multipart 여유 64 KiB까지, 파일 자체는 128 MiB까지 허용합니다. 청크 전송에도 제한을 적용합니다. localhost 또는 사설 IP로 접속하며, 브라우저의 다른 출처에서 보내는 POST는 거부합니다. ffmpeg가 파일 내부의 외부 URL을 열 수 없도록 프로토콜·컨테이너를 제한합니다. 작업 파일의 자동 삭제 기능은 없습니다. 필요하면 서버를 끈 뒤 사용자가 정리하세요. `var/`, 음원, MIDI, 모델 가중치, 개인키·비밀정보는 커밋하지 않습니다.

## 라이선스

직접 만든 코드와 문서는 [MIT](LICENSE)입니다. 함께 들어 있는 채보 코드 일부(CC BY-SA 4.0), 글꼴(OFL-1.1), 악보 그리기 도구(BSD-3-Clause), 평가 자료에는 MIT가 적용되지 않습니다. 목록은 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)에 있습니다.

[코드·모델·평가 음원 라이선스](docs/licenses.md)를 확인하세요. 채보 모델은 CC BY-SA 4.0이며, 합성 밴드 평가에 사용한 STAR 반주는 개별 비상업·동일조건 공유 라이선스의 적용을 받습니다.

ROUND-03는 main `2fe58a5`에서 만든 `feat/round-03-accuracy`에서 진행합니다. PR 생성·병합은 하지 않습니다.

## ROUND-02 분석 설정

FIX-B의 선택 규칙에 따라 기본 경로는 **항상 드럼을 분리**합니다. 분리 전용20곡 micro-F1은0.754614→0.755010으로, 하락0.02 이내 조건을 충족했습니다. 화면에는 **드럼만 녹음이라 빠르게 분석** 옵션 하나가 있고, 이를 선택해야 분리를 건너뜁니다. 화면 기본 요청은 기존 실행 중 서버와도 호환되도록 명시적 `band`를 보냅니다. 새 API는 생략된 `auto`도 항상 분리합니다. 과거 에너지 판정은 `diagnostic_mode`에 진단용으로만 남기며, 실제 경로는 `mode_decision.policy=always_separate`입니다. 이 정책의 분리 적용률과 원 R5 종류 정확도는 별개이며 원 R5는PASS로 주장하지 않습니다.

`docs/runtime-config.json`의 `transcription_strategy`는 기존 서버도 읽을 수 있는 `weak`이며, 새 코드가 `secondary_hat_policy=onsets_only`를 해석해 `weak_onsets`를 사용합니다. 전체 peak 정규화 ADT와1.28초 겹침 추론에 같은 tau-0.8 모델의 진폭 압축2차 검출을 더합니다. 원파형 onset으로 확인한 새 햇은closed로 처리하고 원파형에서 검출한 개방 분류는 유지합니다. 기존 문턱값·게이트·±50ms 매칭은 유지합니다. `tom_postprocess=spectral_adaptive`는 곡 안의 음높이 순서로 기존 탐 라벨만 보정하며, 실제 G8에는미달합니다. `peak08`은 단일 추론이고 `tom_postprocess=identity`는 원래 탐 라벨을 유지합니다. 모델·전처리·후처리 구성별 캐시를 분리합니다.

ADTOF 결합은 기본 **꺼짐**입니다. `transcription_strategy=hybrid` 또는 `overlap_hybrid`, `adtof_enabled=true`를 함께 지정해야 사용합니다. 끄면 각각 `peak08`/`overlap` 경로로 돌아갑니다. 고정 소스와 가중치가 `var/models/adtof-pytorch`에 필요하며 없거나 SHA256이 다르면 명시적으로 실패합니다. ADTOF의 **CC BY-NC-SA 4.0 비상업 조건**과 포트 자체의 별도 이용허락 미확인 문제가 적용됩니다. 상업 배포에 사용하지 마세요. 라이선스 상세는 `docs/licenses.md`를 확인하세요. 기본 ADT 경로에는 ADTOF를 섞지 않습니다.

beat-this final0는 공식 서버 HTTP 500이 재현되어 타격 기반 예비안을 사용합니다. 선택 분할에서 librosa의 템포 범위를 정밀화하고 드럼 백비트·크래시로 첫 강박을 추정하는 `drum-refine`을 골랐습니다. 가장 긴 연주 구간을 기보에 쓰고 원시 이벤트는 보존합니다. 긴 쉼·약한 연주·박자 변화·꾸밈음에는 수동 확인이 필요합니다. 기보는 박 단위 빔, 손/발 2성부, 4마디씩 줄바꿈을 지정합니다. 키트 밖 출력은 그리지 않고 개수를 보고합니다.

사용자 서버와 작업 큐를 보존하는 확인 명령은 `python scripts/round02_browser_smoke.py`입니다. 빈 포트와 별도 `var/qa/round02-fix` 작업 폴더를 사용합니다. 사용자 제공 저작물의 원본은 읽기만 하며 사본·파생물·비교 이미지는 `var/real/`에만 보관합니다. 이미 실행 중인 서버는 새 Python 코드를 자동으로 다시 읽지 않으므로, 사용자가 편한 시점에 재시작해야 전체 수정이 적용됩니다.

## ROUND-03 햇 세부 보정

`hat_postprocess=sustain050`은 고역 잔향과 주변 심벌 타격을 확인해 일부 클로즈 하이햇을 오픈 하이햇으로 보정합니다. 원래 모델의 타격 시각·수·세기는 보존합니다. 선택용 분할과 두 곡의 Lv1만으로 설정을 고정한 뒤 확인용을 한 번 평가했습니다. G7 오픈/클로즈 햇 F1은 **0.566820→0.588235 / 0.594389→0.597586**으로 개선됐지만 둘 다0.60 목표에 못 미칩니다. 청록 Lv2 오픈 햇도 **0.555556→0.574219** 수준이며, 킥·라이드·탐 누락의 해결을 뜻하지 않습니다.

기존 탐 정책과 주력 모델, ADTOF 기본 꺼짐, 화면 디자인을 유지합니다. `hat_postprocess=identity`는 보정을 끄며 정책마다 캐시를 분리합니다. 실제 서버에는 Python 변경 적용을 위한 재시작이 필요합니다. 실행 중인 사용자8000 서버는 자동으로 종료하거나 재시작하지 않습니다. ROUND-03 당시에는 미세조정을 실행하지 않았으며 이후 실험 결과는 아래 ROUND-04를 확인하세요.

## ROUND-04 선택 가능한 미세조정 모델

기본은 **원본 모델**입니다. 내부 검증으로 고정한 미세조정 모델은 G3/G4 micro-F1을 0.754614/0.737640에서 0.838113/0.814542로 올렸지만, 실제곡 하이햇·크래시 회귀로 사전 적용 규칙을 충족하지 못했습니다. G3/G8/R3/R6는 FAIL입니다. [최종 결과와 게이트](docs/ai/results/ROUND-04.md)를 확인하세요.

`docs/runtime-config.json`의 `transcription_checkpoint` 한 값을 `finetuned`로 바꾸거나, 새 서버 프로세스의 환경에 `$env:DRUMSCRIBE_TRANSCRIBER='finetuned'`를 지정해 선택합니다. `original`로 설정하면 원본으로 복귀합니다. 미세조정 가중치나 필수 설정이 없으면 원본 및 원본 후처리로 자동 동작합니다. 모델 SHA와 설정별로 캐시를 분리합니다. 실행 중인 사용자 서버를 자동 재시작하지 않습니다.

가중치·데이터는 저장소에 포함하지 않습니다. 고정된 학습 목록·난수·설정을 사용한 재구성 명령(활성화된 drumscribe 환경, 저장소 루트 PowerShell)은 다음과 같습니다.

```powershell
python scripts/fetch_models.py
python -m training.prepare download
python -m training.launch round04 training.workflow --resume
```

선택 가중치 SHA와 활성화·검증 절차는 [training/README.md](training/README.md)에 있습니다. 저장된 체크포인트의 평가재현과 별개로, 학습재개 비트일치 검사는 7/7 불일치(maxΔ0.002026960)로 FAIL이므로 위 재학습이 동일 가중치 SHA를 보장하지 않습니다. 고정 SHA가 다른 가중치를 기존 동결 결과의 모델로 취급하지 않습니다. E-GMD는 CC BY4.0, ADT_STR 파생가중치는 CC BY-SA4.0이며 STAR 반주의 NC/SA 조건도 별도 적용됩니다. 공개·상용배포 전 권리 검토가 남습니다.

## ROUND-05 실제 곡용 고정 구성

`DRUMSCRIBE_TRANSCRIBER=real_songs`는 `training/round05-selection.json`에 동결한 악기군별 구성을 선택합니다. 하이햇 계열·크래시·나머지 악기의 출처를 각각 하나로 정하며, 같은 악기·같은 onset 중복은 높은 velocity 하나를 보존합니다. 서로 다른 악기의 동시타격은 그대로 둡니다. 필요한 모델을 순서대로 실행하며 선택 파일·가중치·모델 설정의 SHA로 캐시를 분리합니다. 선택 파일이나 필요한 미세조정 가중치가 없으면 원본 모델과 원본 후처리로 동작합니다. `DRUMSCRIBE_TRANSCRIBER=original` 한 설정으로 되돌릴 수 있습니다.

이번 확인에서는 **기본 원본을 유지**했습니다. 공개 세트는 개선됐지만 Shut down·청록의 햇 및 피차일반의 킥·스네어 회귀 등으로 사전 적용 규칙을 충족하지 못했습니다. 원본/미세조정/최종 구성의 실제 수치·처리시간·실패 게이트는 [ROUND-05 결과](docs/ai/results/ROUND-05.md)에 있습니다. 사용자 서버 8000은 자동 재시작하지 않습니다. 긴 쉼이 있는 곡의 연주구간·첫 박 및 현재 지원하지 않는 꾸밈음·롤·악센트 등의 표기는 여전히 검토가 필요합니다.

ROUND-05는 새 학습을 하지 않습니다. 사용자의 악보·영상·정답과 추출물은 학습과 Git 커밋에서 제외합니다. 개화·기존 곡 Lv1 및 고정 E-GMD 선택 분할로 고른 뒤 커밋하고, 피차일반은 확인용으로 한 번만 평가합니다. `var/real/round05-ledger.json`에 완료된 확인 작업은 다시 실행하지 않습니다. 원시 지표를 재집계해도 확인 후 구성을 다시 고르지 않습니다.

확인을 시작한 뒤 A/B 명령을 다시 실행하면 장부를 초기화하거나 후보를 재선택하기 전에 거부합니다. 새 실험은 새로운 사전 분할·확인 계획을 별도로 승인받아 진행합니다.
