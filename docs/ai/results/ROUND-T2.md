# ROUND-T2 채보 속도와 결과 동일성

브랜치 `feat/round-t2-speed`. 기준본 `aa3374b`, 지시서 단독 커밋 `f55ba41`, 구현·측정 스크립트 최종 고정본 `b8256d4aca20aeb3a6e71c49b7bfac51253b453b`.

| 게이트 | 판정 | 측정값 |
|---|---|---|
| G1 | 통과 | FFmpeg E2E 모듈을 수집 전에 제외했다. Python 기존 200개와 신규 3개, Node 11개 통과. 기준본과 PDF 출력 해시 8/8 일치 |
| S1 | 통과 | 독립 연주 20개 × 30초. 청크 720/720 (100.0000%), 이벤트 4,060/4,060개, 곡별 일치율 최저 100.0000%, 묶음 onset micro F1 1.000000 |
| S2 | 통과 | CPU 원본 sample과 증분 토큰 텐서 일치. 서로 다른 EOS 시점과 길이 제한을 확인했다. 세 출처의 통합 배치와 독립 실행은 토큰열·노트 텐서가 일치했다 |
| S3 | 보고 | 공개 녹음 23개 CPU 채보 시간 합계 17809.59초 → 1557.46초. 합계 비율 8.75%, 곡별 비율 중앙값 9.60%. 별도 단독 실행 20.06% |
| R1 | Claude GPU 측정 대기 | |

## 채보 계산

ADT-STR의 탐욕 선택, 위치 인코딩, 정규화 순서와 유한 causal mask를 유지했다. 원본은 미래 위치의 점수에서 10,000을 뺀다. 공개 음원의 첫 층에서 이보다 큰 내적이 관측되어 새 토큰이 이미 계산한 앞 위치의 출력을 바꿀 수 있었다. 공개 청크 하나에서 두 번째 위치를 붙였을 때 첫 층의 기존 출력 최대 차이는 0.3626이었다. 단순히 과거 K/V를 고정한 시제품은 다른 토큰을 냈다.

고정본은 층마다 encoder memory의 K/V를 한 번 투영한다. self-attention은 기존 Q/K/V와 행별 최대 점수를 보존한다. 새 키 또는 교체한 키가 유한 마스크를 통과해 과거 위치에 영향을 줄 수 있으면 가장 이른 해당 위치부터 다시 계산한다. 종료한 행은 남은 배치와 캐시에서 제거한다. 원본·반 칸 이동·압축 파형의 청크를 이어서 처리한 뒤 원래 출처와 시작 샘플 기준으로 노트를 복원한다. 조용한 도입부의 조건부 추가 검출은 원본 경로를 사용한다.

기준 작업 폴더와 기능 작업 폴더의 model.safetensors SHA-256은 모두 `f94d1773d929166e0a3f63d305975aa6667512f8a71d7706872e1f8b23ca930b`였다. 기본 배치 크기는 `docs/runtime-config.json`의 `transcription_batch_size` 8이다. CUDA 메모리 부족 시 처리 중인 배치를 절반으로 줄이며, 1개에서도 실패하면 오류를 전달한다. CPU에서 예외를 주입해 청크 순서와 재시도 범위를 확인했다. 정밀도는 FP32이며 제품 진행 문구와 백분율은 기존 값을 쓴다.

## 공개 CPU 측정

E-GMD 음원은 CC BY 4.0, ADT-STR 원본 및 이를 바탕으로 작성한 디코더는 CC BY-SA 4.0이다. 기존 설치를 사용했다. [평가 자료 출처와 라이선스](../../../evaluation/datasets/drums_only.json)

Ryzen 7 7800X3D, PyTorch 2.8.0, CPU 스레드 4개, 기본 weak_onsets와 설정된 후처리를 사용했다. 공개 E-GMD 평가 음원 폴더에서 경로순으로 원 길이 30초 이상이며 파일 기본명이 중복되지 않는 앞 20개를 선택했다. PCM 해시는 모두 달랐지만 드러머·세션·연주 번호로 확인한 독립 연주는 17개였다. 같은 경로순·길이 조건으로 다른 연주 3개를 추가했다. 각 연주의 첫 녹음만 택한 주 집합은 20개·600초이며, 키트 변형 3개를 포함한 전체 집합은 23개·690초다. 매번 첫 30초를 같은 float32 PCM WAV로 기록하고 원본 체크포인트와 채보 함수로 비교했다. 원본 경로는 출처마다 원래 ADTTranscriber와 sample을 호출한다. 추론 캐시의 기존 이벤트는 사용하지 않았다. [입력 목록과 PCM 해시](../../../var/qa/round-t2/clip-manifest.json) · [곡별 측정값](../../../var/qa/round-t2/public-paired.json) · [청크별 해시와 원시 이벤트](../../../var/qa/round-t2/paired/)

토큰은 출처·청크 순서대로 첫 EOS까지 비교하며 배치 동료 때문에 붙는 반복 EOS는 제외한다. 이벤트는 악기와 정수 velocity가 같고 onset 차이가 양끝 포함 1ms 이내인 일대일 쌍을 센다. 분모는 두 이벤트 수 중 큰 값이다. 묶음 평가는 기존 5개 악기군, ±50ms, 시각 보정 없이 곡별 TP·FP·FN을 더했다.

키트 변형까지 포함한 23개에서도 청크 828/828 (100.0000%), 곡별 이벤트 일치율 최저 100.0000%, 묶음 micro F1은 1.000000이었다. 이벤트 4,699개가 일치했다(원본 4,699개, 최적화 4,699개). 23개 녹음 모두 offset을 포함한 원시 이벤트 목록이 완전히 같았다. 묶음 TP 4,625, FP 0, FN 0. S1 기준은 토큰 99.5%, 모든 곡의 이벤트 99.9%, 묶음 micro F1 0.999다.

| 공개 발췌 파일 | main 초 | 최적화 초 | 시간 비율 | 동일 청크/전체 | 이벤트 일치/분모 |
|---|---:|---:|---:|---:|---:|
| drummer1/eval_session/2_funk-groove2_105_beat_4-4_16 | 978.39 | 74.92 | 7.66% | 36/36 | 207/207 |
| drummer1/eval_session/5_funk-groove5_84_beat_4-4_15 | 147.75 | 29.58 | 20.02% | 36/36 | 222/222 |
| drummer1/eval_session/6_hiphop-groove6_87_beat_4-4_15 | 700.70 | 45.18 | 6.45% | 36/36 | 183/183 |
| drummer1/eval_session/6_hiphop-groove6_87_beat_4-4_36 (키트 변형) | 501.03 | 26.95 | 5.38% | 36/36 | 192/192 |
| drummer1/session1/239_funk-purdieshuffle_130_beat_4-4_52 | 1353.15 | 147.10 | 10.87% | 36/36 | 214/214 |
| drummer1/session1/4_jazz-funk_116_beat_4-4_1 | 1143.64 | 109.84 | 9.60% | 36/36 | 319/319 |
| drummer1/session2/110_rock-prog_190_beat_4-4_15 | 765.32 | 48.63 | 6.35% | 36/36 | 247/247 |
| drummer1/session2/110_rock-prog_190_beat_4-4_35 (키트 변형) | 1238.61 | 79.98 | 6.46% | 36/36 | 264/264 |
| drummer5/eval_session/10_soul-groove10_102_beat_4-4_51 | 282.48 | 24.37 | 8.63% | 36/36 | 174/174 |
| drummer5/eval_session/2_funk-groove2_105_beat_4-4_52 | 1746.48 | 181.16 | 10.37% | 36/36 | 191/191 |
| drummer5/eval_session/3_soul-groove3_86_beat_4-4_52 | 1352.54 | 182.81 | 13.52% | 36/36 | 247/247 |
| drummer5/eval_session/4_soul-groove4_80_beat_4-4_51 | 30.54 | 11.44 | 37.45% | 36/36 | 138/138 |
| drummer5/eval_session/6_hiphop-groove6_87_beat_4-4_52 | 891.59 | 41.12 | 4.61% | 36/36 | 168/168 |
| drummer5/eval_session/8_rock-groove8_65_beat_4-4_16 | 1331.33 | 59.32 | 4.46% | 36/36 | 119/119 |
| drummer5/eval_session/9_soul-groove9_105_beat_4-4_16 | 1125.97 | 48.69 | 4.32% | 36/36 | 180/180 |
| drummer5/eval_session/9_soul-groove9_105_beat_4-4_51 (키트 변형) | 50.16 | 17.11 | 34.11% | 36/36 | 183/183 |
| drummer5/session1/12_latin-brazilian-sambareggae_96_beat_4-4_52 | 1029.89 | 102.59 | 9.96% | 36/36 | 285/285 |
| drummer5/session1/7_latin-brazilian-maracatu_96_beat_4-4_15 | 1755.73 | 213.70 | 12.17% | 36/36 | 303/303 |
| drummer7/eval_session/10_soul-groove10_102_beat_4-4_15 | 58.22 | 19.25 | 33.07% | 36/36 | 193/193 |
| drummer7/eval_session/2_funk-groove2_105_beat_4-4_15 | 59.38 | 20.68 | 34.82% | 36/36 | 203/203 |
| drummer7/eval_session/6_hiphop-groove6_87_beat_4-4_15 | 75.20 | 18.16 | 24.15% | 36/36 | 188/188 |
| drummer7/eval_session/8_rock-groove8_65_beat_4-4_1 | 466.81 | 18.57 | 3.98% | 36/36 | 112/112 |
| drummer7/eval_session/9_soul-groove9_105_beat_4-4_52 | 724.68 | 36.34 | 5.01% | 36/36 | 167/167 |

모델은 프로세스 안에서 먼저 로드했다. 속도는 오디오 읽기부터 후처리까지의 채보 경과 시간이다. 모든 공개 녹음은 측정 스크립트의 measure·compare로 처리했다. 처음 20개 녹음은 원본과 최적화본을 별도 프로세스에서 실행했다. 추가한 3개 녹음은 파일별로 두 방식을 차례로 실행했다. 측정 작업은 같은 CPU를 공유했으며 일부 구간에서 회귀 테스트도 함께 실행했다. 분리·박 추적·모델 초기화 시간은 채보 시간에서 제외했다.

| 공개 녹음 23개 합계 | 모델 호출 초 | 나머지 채보 초 |
|---|---:|---:|
| main | 17806.11 | 3.48 |
| 최적화 | 1555.20 | 2.26 |

PowerShell에서 위 입력 목록으로 같은 비교를 실행할 수 있다.

```powershell
$clips = (Get-Content -Raw -Encoding UTF8 var/qa/round-t2/clip-manifest.json | ConvertFrom-Json).source
python -m scripts.round_t2_speed --device cpu --threads 4 --seconds 30 --output var/qa/round-t2/comparison.json $clips
```

CLI는 파형 준비, 모델, 탐 후처리, 햇 후처리, 나머지 채보를 기록한다. 길이가 원래 1.92초인 별도 공개 파일에서 이 CLI를 실행해 양쪽의 3개 청크와 이벤트를 확인했다. 이 파일에서 기준 커밋을 직접 실행한 결과도 측정기의 원본 경로와 3개 토큰열·12개 이벤트가 일치했다. [CLI 단계별 JSON](../../../var/qa/round-t2/cli-smoke.json)

독립 연주 20개의 CPU 채보 시간 합계는 16019.79초 → 1433.42초로, 원본의 8.95%였다.

별도 CPU 순차 측정은 공개 목록의 두 번째 30초 발췌에서 실행했다. 다른 ROUND-T2 측정 프로세스가 끝난 뒤 같은 프로세스에서 원본과 최적화본을 차례로 실행했다. [단독 순차 측정](../../../var/qa/round-t2/sequential.json)

| 30초 단독 실행 | 파형 준비 초 | 모델 초 | 탐 초 | 햇 초 | 기타 초 | 총 초 |
|---|---:|---:|---:|---:|---:|---:|
| main | 0.006 | 144.967 | 0.000 | 0.025 | 0.542 | 145.540 |
| 최적화 | 0.004 | 29.136 | 0.000 | 0.028 | 0.025 | 29.193 |

단독 시간 비율은 20.06%였다.

## 회귀와 실행 격리

Python은 `--ignore=tests/test_e2e.py`로 FFmpeg 모듈을 사전 제외하고 격리된 jobs·uploads·scores·practice log·pytest 임시 경로에서 실행했다. 체크아웃에 빠진 공개 평가 fixture는 원본 읽기 전용 사본과 동일 구성의 공개 MusicXML로 준비했다. 공개 데이터셋 경로에 임시로 복사한 100개 파일은 시험 후 원본과 SHA-256을 대조하고 정리했다. Node는 `node --test tests/*.mjs`로 실행했다. 브라우저 CDP 전용 `round_f2_audio.js`는 Node 테스트 목록에 포함되지 않는다.

자작 vector·outline·engraved·voices PDF를 기준 커밋에서 추출한 코드와 작업 브랜치 코드로 각각 판독·확정하고 events.json과 score.musicxml의 SHA-256을 비교했다. [기준 해시](../../../var/qa/round-t2/hash-base/hashes.json) · [최적화본 해시](../../../var/qa/round-t2/hash/hashes.json)

격리된 앱 lifespan에서 시작 전 ADT·htdemucs 로드 횟수는 각각 0, 시작 직후 각각 1, 재호출 후에도 각각 1이었다. 로드 실패는 로그에 남기고 이후 오디오 작업에서 다시 시도하도록 했다. 종료 후 작업 실행기는 해제됐다. 첫 장치 점검에서 Windows의 빈 CUDA_VISIBLE_DEVICES만으로 CUDA가 감지되어 모델 로드 전에 중단했다. 빈 값을 CPU로 해석하게 고친 뒤 모든 채보를 CPU에서 실행했다. 종료 확인 시 검증 포트 8800~8849의 리스너는 0개였다. HTTP 검증 서버를 띄우지 않았으며 8000번 사용자 앱과 실제 곡 측정 세트에 접근하지 않았다. [시작·종료 확인](../../../var/qa/round-t2/startup/proof.json)

## 실제 곡 GPU 측정

| 채보 시간 중앙값 비율 | 묶음 micro F1 | 앞 8마디 재현율 |
|---|---|---|
| | | |
