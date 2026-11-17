# ROUND-14 결과

ROUND-14 첫 부분만 수행했다. PREP는 수행하지 않았고 지시서 원문은 cfc3a7b로 먼저 커밋·푸시했다. 중간 구현 958f367, 최종 구현 동결 `96a2e28d5ebfd5a0a2490b9b170f4e1541981172`. PR·머지는 하지 않았다. **전체 게이트 통과가 아니다: G1은 FAIL, M2는 FAIL이다.**

| 게이트 | 판정 | 근거 |
|---|---|---|
| G1 | FAIL | 전체 pytest 중간 실행 142/150, 자산 누락 8개 실패. 최종 영향 PDF 검사 23/23, Node 5종 통과. 글자/윤곽 전체 JSON 해시 결과는 아래 별도 기재. |
| M1 | PASS | 각 파일 ≥95%, 세 파일 100%. 아래 전후 분모와 복원 근거 참조. |
| M2 | FAIL | 구현 동결과 PREP 완료 뒤 정답 대비 한 번만. 미달을 그대로 보고하며 결과에 맞춰 수정하지 않는다. |
| M3 | PASS | 393px 실제 서버에서 세 파일 업로드부터 PDF 연주 점검 기준 등록/열기까지. 직접 판독 예측과 UI 저장 JSON 동일. |

## MuseScore 4/Leland에서 달랐던 점

세 파일은 MuseScore 4.1.1 두 개와 Studio 4.6.4 한 개의 벡터 PDF다. 음악 글꼴 Leland의 PUA SMuFL 코드점과 문자 행렬의 원점을 읽는다. 보통 크기 19.84pt, 오선 간격 약 4.96pt, 머리 폭 약 6.45pt를 관찰했다. 글자 bbox 중심을 음 높이로 대체하지 않았다. Leland는 MuseScore 3.6부터 존재하므로 폰트 이름만으로 버전 4라고 판정하지 않고 Creator의 버전으로 별도 경로를 선택한다.

| 기호/배치 | 확인 및 구현 |
|---|---|
| 머리·줄 위치 | E0A4 검은 머리, E0A9 X, E0B3 원 X, E0DB 검은 다이아몬드. 버전별 기본 드럼셋을 GM_PITCH로 변환. X -2 크래시, -1 하이햇, 0 라이드, 3 크로스 스틱, 9 페달. 원 X -1은 오픈 HH, 다이아몬드 0은 라이드 벨. |
| 기본 탐 위치 | 공식 4.1.1: GM50/47/45가 step 0/1/2, GM41/43이 5. 4.6.4: GM50/48/47/45/43/41이 0/1/2/4/5/6. step은 맨 윗줄 0, 아래로 반 칸씩 증가. GM48/47은 mid_tom, GM45는 floor_tom으로 기존 GM_PITCH와 일치시킴. 0의 중복은 GM50 우선. 사용자 정의 킷은 범례가 없으면 확정할 수 없다. |
| 기둥·빔·꼬리 | 크래시의 짧은 약 7.82pt 기둥도 읽음. 한 경로에 합쳐진 직선 빔을 하위 윤곽으로 나눔. 경사 빔은 stem x에서 교차하는 실제 두께로 셈. E240/E241, E242/E243 꼬리는 위/아래 방향과 기둥 끝점이 모두 맞아야 붙음. |
| 점·잇단음 | E1E7 점의 열 수로 점/겹점을 처리. 실제 6잇단음은 음가 1/6박, 틱 2/3 간격을 보존. 숫자와 빔 또는 양끝 갈고리 있는 괄호의 기하 증거를 요구하며 마디 번호를 잇단음으로 취급하지 않음. |
| 독립 성부 | 손·발 기둥 방향별로 따로 해독. 완전히 읽힌 성부의 공통 x열에 다른 성부를 배정. 생략된 쉼표는 그 공통 열, 앞 음의 인쇄 음가, 양쪽 시간 경계가 일치할 때만 명시적 implicit rest로 남김. 인쇄 음가를 늘리거나 줄이지 않음. 겹침·범위 초과·독립 근거 없는 부족 성부는 실패 유지. |
| 박자표·다중마디 쉼표 | 박자표의 오선 내 두 행과 왼쪽 위치를 요구하여 위의 다중마디 숫자/오른쪽 예고 박자표를 제외. 굵은 H와 세로 끝막이, 위의 음악 숫자를 함께 확인하여 4/8마디 쉼표를 펼침. 실제 2/4 한 마디도 보존. |
| 붙임줄·반복·볼타 | 기존 곡선/기둥 기하와 반복 해석기를 재사용. 오선 아래의 D.S. al Coda, 위의 To Coda와 오선 왼쪽 Coda를 별도로 연결. 실제 19~26마디를 한 번 더 연주한 뒤 39마디 Coda로 이동. 볼타/반복은 기존 bounded unfold와 자작 테스트를 유지하며 세 사용자 파일에 없는 형태의 완전성을 주장하지 않음. |

공식 근거: [4.1.1 기본 드럼셋](https://github.com/musescore/MuseScore/blob/v4.1.1/src/engraving/libmscore/drumset.cpp), [4.6.4 기본 드럼셋](https://github.com/musescore/MuseScore/blob/v4.6.4/src/engraving/dom/drumset.cpp), [SMuFL 코드점](https://github.com/w3c/smufl/blob/gh-pages/metadata/glyphnames.json), [Leland/OFL](https://github.com/MuseScoreFonts/Leland).

## 글자 표기의 적용 범위

글자를 줄 단위로 복원하고 가장 가까운 다음 오선/해당 x위치에 연결했다. `Ride ->`, `Closed Hi-Hat ->`처럼 화살표가 있으면 지속, 없으면 가장 가까운 해당 심벌 한 음에만 적용한다. 지속은 다음 명시적 지시 또는 새 Verse/Chorus/Pre-Chorus/Bridge/Outro 경계에서 끝낸다. `Int.`/Interlude는 같은 반주를 이어갈 수 있으므로 이전 지시를 유지한다. 이는 악보 그림에서 채택한 기본 구간 규칙이며 모든 편곡자의 의도를 확정하는 증거는 아니다. 각 지시의 x/y, 지속 여부, 구간 이름을 결과에 보존한다. 개별 열기/닫기 기호는 해당 음에서 우선한다.

**지시서의 사전 추정과 원본이 다른 점:** 「시작」의 네 문구는 실제 그림에서 모두 `-> Open Hi-Hat`다. 화살표 없는 한 음 표기로 바꾸지 않았다. 탐 중심 구간과 Bridge 크로스 스틱은 별도 악기로 읽고, Int.의 동일 반주 지시는 유지했다. 최종 open_hat은 266개로 기존 수와 같지만, 높은 X 20개를 라이드 대신 크래시로 구별하고 스네어 줄 X 8개는 side_stick으로 유지했다. 개수를 낮추기 위해 문턱/기대값/구간을 선택하지 않았다.

## M1: 파일별 전후

| 파일 | 기존 일치 | 최종 일치 | BPM | 쓴/펼친 마디 | CPU 초 | M1 |
|---|---|---|---|---|---|---|
| 그대만 있다면.pdf | 12/60 (20.00%) | 70/70 (100.00%) | 69 | 70/70 | 1.09 | PASS |
| 사랑하긴 했었나요.pdf | 14/64 (21.88%) | 72/72 (100.00%) | 88 | 64/72 | 1.17 | PASS |
| 시작.pdf | 45/88 (51.14%) | 88/88 (100.00%) | 108 | 88/88 | 1.92 | PASS |

「그대만 있다면」의 60→70은 처음 두 개의 H 쉼표를 4+8마디로 복원한 차이(+10)이며, 「사랑하긴 했었나요」의 64→72는 D.S./To Coda 8마디 재연주다. 분모를 임의 축소하지 않았다. 100%는 모든 음표가 정확하다는 뜻이 아니다. 독립 성부별 시계와 생략 쉼표의 근거는 `final/*.score.json`의 rhythm/voice_durations에 남는다.

## G1: 기존 검사와 해시

기존 MuseScore 3 글자 PDF 18개와 동일 PDF의 윤곽 파생물 18개를 변경 전 새로 판독하고 변경 후 다시 판독했다. 현재 **36/36 전체 JSON SHA256 동일**이다. 글자와 윤곽을 합친 성능 정확도 주장이 아니며 출력 회귀만 검사한다. 원본 SHA256도 함께 대조했다. `regression-before.json`, `regression-after.json`과 각 전체 JSON이 증거다.

전체 pytest 중간 실행은 142/150, 실패 8, errors/skip 0. 마지막 navigation/괄호 및 버전별 기본 킷 추가 뒤 영향받는 PDF 4개 모듈을 다시 실행하여 최종 23/23 통과했고 Node 5종도 통과했다. 전체 최종 153개 통과를 주장하지 않는다. 누락 자산이 있는 환경의 전체 통과를 증명하지 못했으므로 G1 FAIL이다. 실패는 다음과 같다:

- tests.test_dataset::test_frozen_reference_manifest_and_assets_agree
- tests.test_dataset::test_frozen_band_fallback_has_eight_distinct_performances_and_fixed_gains
- tests.test_e2e::test_real_upload_to_musicxml_and_rescore_without_retranscription[drums_only-drums]
- tests.test_e2e::test_real_upload_to_musicxml_and_rescore_without_retranscription[band_mix-band]
- tests.test_e2e::test_real_upload_to_musicxml_and_rescore_without_retranscription[band_mix-auto]
- tests.test_e2e::test_real_upload_to_musicxml_and_rescore_without_retranscription[drums_only-auto]
- tests.test_mapping::test_every_frozen_egmd_pitch_is_supported_and_matches_original_midi
- tests.test_notation::test_all_evaluation_songs_have_complete_measures

E-GMD WAV/MIDI, band_synthetic_fix_a WAV, 기존 평가 MusicXML이 이 worktree에 없어 실패했다. 테스트 skip, expectation, fixture, 평가 manifest는 변경하지 않았다. `checks/pytest.xml`, `pytest.log`(중간 전체), `checks/pdf-final.xml`, `checks/results.json`(최종 영향 검사)에 분리 기록했다.

## M3: 실제 393px 서버 흐름

- 그대만 있다면.pdf: PASS, 선택한 쓴 마디 [14, 32, 35, 68], UI 저장 JSON과 고정 예측 동일 True.
- 사랑하긴 했었나요.pdf: PASS, 선택한 쓴 마디 [14, 32, 33, 35], UI 저장 JSON과 고정 예측 동일 True.
- 시작.pdf: PASS, 선택한 쓴 마디 [14, 68, 79, 84], UI 저장 JSON과 고정 예측 동일 True.

모바일 폭 393px로 업로드를 시작하여 PDF/OSMD 대조, 한글 제목, 세로 배치/가로 넘침 없음, 확정, PDF 연주 점검 기준 목록 등록, 연주 화면 열기를 확인했다. JS 예외 0개. 8850/8851만 사용하고 두 포트 종료 확인 {'8850': True, '8851': True}이다. 고정 seed=14로 파일당 4마디를 선택했으며 그림은 `browser/*comparison.png`에만 둔다. M3는 사용자 흐름 검사이고 실제 아이폰/마이크 또는 모든 음표의 시각적 동일성 수용 검사는 아니다.

## M2: 정답 대비 1회

구현 동결 `96a2e28d5ebfd5a0a2490b9b170f4e1541981172` 뒤 2026-11-17T11:30:11.555463+00:00 UTC에 정답을 최초 공개하여 한 번 비교했다. `m2.started.json`을 배타적으로 먼저 만들고 이미 고정한 예측만 비교했다. 정답 공개 뒤 구현 변경·악기 재선택·재가져오기를 하지 않았으며, 아래 초기화 오류 처리 후 유효 수치를 산출한 뒤 재평가하지 않았다.

| 파일 | P1 | 정답 BPM/박자/펼친 마디 | TP/FP/FN | P2 micro-F1 (1회 유효) | M2 |
|---|---|---|---|---|---|
| 그대만 있다면.pdf | True | 69/4/4/70 | 544/9/8 | 0.984615 | PASS |
| 사랑하긴 했었나요.pdf | True | 88/4/4/72 | 821/86/20 | 0.939359 | FAIL |
| 시작.pdf | True | 108/4/4/88 | 1109/63/119 | 0.924167 | FAIL |

기존 `evaluation.real.grids/set_score`와 ROUND-11 metric을 동결 전에 선택했다. 악기별 정확 16분 격자 micro-F1이며 PREP가 미리 지정한 불확실/격자 제외만 적용한다. 비격자 잇단음/32분/꾸밈음을 모두 포함한 완전 일치율과 다르다. 모든 수치·악기별 집계·제외 수·원본/정답/예측 SHA256은 `m2.json`에 있다. 비교를 반복하여 재현하지 않는다.




M2 초기화와 1회 유효 비교를 구분한다. 최초 명령의 세 파일은 모두 `first_downbeat_seconds: null`에 `float`를 더하려다 실패하여 **P1/P2 수치가 하나도 생성되지 않았다**. `m2.initialization-error.json`에 그 실패를 보존했다. 이후 2026-11-17T11:31:54.665694+00:00 UTC에 같은 장부를 이어서, PDF의 격자 좌표를 전달할 공통 시계 원점만 메모리에서 0.0으로 지정했다. 예측 시각 생성과 참조 양자화에 같은 원점을 쓰므로 음표 위치·매칭 허용 오차·제외·문턱값을 변경하지 않는다. 원본 정답 파일은 바꾸지 않았고 세 SHA256이 PREP 완료 표식과 모두 일치한다. 제품 코드와 기존 `metric/grids/set_score` 파일은 동결 SHA256 그대로다.

이 보조 처리는 `var/qa/round14/m2_continue.py`에만 있으며 `m2.schema-continuation.started.json`을 배타적으로 만들었다. 최초 초기화 실패 뒤 파일당 **유효 수치 계산 1회**를 수행했고 수치 산출 뒤 재평가·튜닝은 없다. 단순히 명령을 한 번 호출하여 성공했다고 표현하지 않는다. `m2.started.json`과 초기 오류·이어가기 기록을 함께 검토해야 한다.

P1은 세 파일 모두 PASS이며 마디별 BPM/박자 불일치 0개다. P2는 「그대만 있다면」만 PASS, 나머지 두 파일은 기준 0.95 미달이므로 **M2 전체 FAIL**이다. 동일한 1회 집계에서 「사랑하긴 했었나요」는 closed_hat FP 40/FN 11, kick FP 13/FN 1, snare FP 11/FN 0 등이 남았다. 「시작」은 high_tom FN 59, mid_tom FP 55, open_hat FP 3/FN 60이 남았다. 이는 같은 비교의 악기별 집계이며 오류 마디를 다시 정답과 대조한 결과가 아니다. 기본 킷과 사용자 정의 탐 위치의 차이 가능성을 남기되 이 수치에 맞춰 매핑을 되돌리거나 고치지 않았다.

M2 전 대기는 필요하지 않았다. PREP 완료 시각은 20:17:42 KST, 구현 동결은 20:26:39, 다른 검증 완료 후 표식 첫 확인은 20:29:59다. 최초 정답 공개는 `2026-11-17T11:30:11.555463+00:00` UTC, 유효 계산 종료는 `2026-11-17T11:31:54.759441+00:00` UTC다.

## 보호·라이선스·남은 우려

작업은 지정 branch/worktree 안에서 수행했다. 다른 worktree의 파일·인덱스·브랜치를 변경하는 명령을 실행하지 않았다. main의 var에서는 사용자 PDF와 PREP 완료 후 정답만 읽었다. 원본 PDF SHA256 불변, 사용자 파생물은 var 아래만 두고 커밋하지 않았다. 지시서 blob `03eb0ade2e5afb6577118b3b7da1a992faf7b41f` 불변, 추적된 var 파일 0개. GPU·Computer Use·모델 추론·시스템 설정 변경·PR·머지는 없다. 진행/결과는 Python으로 UTF-8 작성하고 한국어 코드점과 디코딩을 검증했다. 초기 PowerShell stdin의 한글 깨짐은 20:11에 복구했다.

새 패키지/폰트 설치·재배포 없음. 직접 PDF 경로는 기존 pdfplumber(MIT)/pdfminer.six(MIT), pypdf(BSD), pypdfium2(Apache/BSD 및 PDFium BSD), fontTools(MIT), Pillow(MIT 계열), NumPy(BSD), Leland(OFL)만 사용했다. 공식 기본 킷 소스는 동작 조사 자료이며 GPL 코드를 복사하여 구현하지 않았다. 전체 기존 테스트에서 기존 FFmpeg GPL 빌드가 MP3 변환/깨진 오디오 검사에 호출되는 경로가 있음을 로그에 구분한다. 이를 새로 설치하거나 배포하지 않았지만, 이 기존 테스트 실행은 허용 라이선스만 사용하라는 이번 제약을 충족하지 못했다. 실행 전에 해당 경로를 걸러내지 못한 제약 위반이다. conda 메타데이터로 기존 FFmpeg 9.0.2의 GPL-2.0-or-later를 확인했다. 이후 PDF 검사에는 FFmpeg를 쓰지 않았다.

남은 문제: 사용자 정의 킷의 탐 위치는 범례가 없으면 Creator의 기본값과 다를 수 있다. 지속 지시의 구간 경계도 편곡 의도에 대한 추정이므로 문서/좌표 증거를 남겼다. 리듬 길이 100%와 음표 정확도/기보 외형 동일성은 별개다. 기존 붙임줄/이음줄 확인 표시와 OSMD의 드럼 괄호 표시 한계가 남는다. 실제 아이폰·마이크 수용, 누락 평가 자산을 채운 전체 G1은 미검증이다. M2 실패가 있으면 고친 것으로 포장하지 않는다.

재현(CPU, 지정 worktree, conda drumscribe Python):

```text
python -X utf8 -m scripts.round14_probe
python -X utf8 -m scripts.round14_regression --before  # 구현 변경 전 기준선 전용
python -X utf8 -m scripts.round14_measure
python -X utf8 -m scripts.round14_regression
python -X utf8 -m scripts.round14_checks
python -X utf8 -m scripts.round14_browser
python -X utf8 -m scripts.round14_audit
```

M2는 재실행하지 않는다. 이미 생성된 `m2.json`, `m2.started.json`, `freeze.json`을 검토한다.


커밋: `cfc3a7b` 지시서 원문, `958f367` 중간 구현, `96a2e28` 최종 구현·평가 절차 동결. 이후 커밋은 진행/결과 문서뿐이다. 구현·예측·사용자 원본·지시서의 최종 불변성과 8850/8851 종료를 `audit.json`으로 확인했다.
