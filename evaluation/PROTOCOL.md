# ROUND-01 평가 프로토콜

목록 및 정답을 추론 전에 커밋한다. 수치가 낮아도 세트, 모델 출력 임계값, 게이트, 50ms 허용 오차를 바꾸지 않는다. `evaluation/datasets/*.json`은 고정 목록이며 음원과 MIDI는 Git 제외다.

E-GMD v1.0.0 공식 test split, 4/4에서 키트 이름의 사전순 첫 3개(60s Rock, 808 Simple, 909 Simple)를 사용한다. `SHA256('ROUND-01:' + audio_filename)` 순서로 키트당 4개의 서로 다른 연주를 먼저 고른다. 이후 같은 순서에서 G7 정답 타격 30회 미만인 악기에 정답을 추가하는 후보만 더 넣는다. 추가 시 서로 다른 키트로 녹음된 같은 연주도 포함할 수 있다. 이 확장은 정답 MIDI만으로 결정하며 예측 또는 F1은 보지 않는다. 범위 요청으로 ZIP 디렉터리와 필요한 항목만 다운로드하고 zipfile의 CRC 검사와 개별 SHA256을 기록한다.

동일 악기 클래스의 원시 onset을 시간순으로 정렬한다. 가장 이른 두 onset이 ±0.050초 이내이면 한 번만 매칭하고 둘 다 소비한다. 예측이 너무 이르면 FP, 정답이 너무 이르면 FN으로 남긴다. 이 순서 매칭은 1차원 고정 허용 구간에서 최대 개수의 일대일 매칭을 만든다. 양자화된 좌표나 박자 보정 결과로 F1을 재지 않는다.

- micro-F1 = 2TP/(2TP+FP+FN), 전 곡·kick/snare/hat 합산.
- 클래스별 F1도 전 곡 TP/FP/FN 합으로 계산한다.
- 곡별 평균은 각 곡의 3종 micro-F1의 산술평균이다. 분모가 0인 F1은 0으로 정한다.
- kick/snare/hat 밖의 악기는 기본 3종 평가의 TP/FP/FN에서 제외한다. 세부 G7은 별도 같은 규칙으로 계산한다.
- 탐은 G7에서 3종 합산, 별도 표에서 3종 개별 수치도 제공한다. Ride bell은 모델이 별도 출력하지 못해 ride로 묶는 정책을 매핑 문서에 명시했다.
- G3: micro ≥0.85, 모든 기본 클래스 ≥0.75, 곡별 평균 ≥0.80, 최소 10곡·3키트.
- G4: micro ≥0.75, 모든 기본 클래스 ≥0.65, 곡별 평균 ≥0.70, 최소 8곡.
- G7: crash/ride/open_hat/closed_hat/tom 각각 F1 ≥0.60 및 정답 ≥30타격. 표본 부족은 통과로 간주하지 않는다.

원시 예측 캐시는 `var/evaluation/<set>/<id>.json`, 버전 관리할 집계·곡별 수치는 `evaluation/results/`에 둔다. 모델 버전·음원 SHA가 다른 캐시를 재사용하지 않는다. 밴드 평가는 반드시 분리를 먼저 수행하며 정답 드럼 stem을 분리 결과 대신 넣지 않는다.

## 승인된 밴드 합성 예비안

공식 STAR Drums preview ZIP(MD5 `1feacdce05f963db0e6ce1d3a5aa35fc`)에는 mix가 4곡뿐이다. 최소 8곡을 확보할 수 없어 지시서 8절 예비안을 사용했다. 이 결과는 STAR preview 원 세트의 8곡 측정으로 표시하지 않는다.

고정 drums_only 목록에서 길이 10초 이상인 첫 8개의 서로 다른 연주를 사용한다. 정답 MIDI를 GeneralUser GS 2.0.3 공개 샘플로 FluidSynth 2.6.2에서 렌더링한다. 드럼 프로그램은 0/8/16 순환, reverb/chorus off, synth gain 1, 44100Hz. MIDI에 0.5초의 알려진 킥을 넣은 독립 pilot 파형으로 선행 지연 31 samples(0.702948ms)를 확인하고 모든 합성 드럼에서 동일하게 제거했다. 모델 예측으로 정렬하거나 허용 오차를 늘리지 않았다.

STAR preview의 공개 non-drum stem 4개를 경로 정렬 후 순환 배정한다. 반주가 짧으면 반복한다. 드럼 gain 1.0, 반주 gain 0.5를 고정하고 합 전체에만 `0.95/max(1, peak)`를 적용한다. 렌더된 8개 드럼의 PCM 클리핑 표본은 0개임을 합성 후·추론 전 확인했다. 곡 목록·해시·공통 스케일·파일 출처는 band_mix.json에 고정하고 `8758f84`에서 추론 전에 커밋했다. 합성 음원의 일반화 한계와 반주 stem의 비상업 라이선스는 별도 보고한다.

재생성 검사에서 libsndfile FLOAT WAV의 PEAK 청크에 현재 생성 시각이 기록되어 파일 해시만 달라지는 현상을 확인했다. 8곡 모두 PCM 샘플 차이는 0이었다. 최초 평가 파일의 PEAK 시각을 manifest 메타데이터에 보존하고 재생성 시 그 헤더 필드만 동일하게 기록하도록 수정했다. 곡 목록·오디오 샘플·기존 음원 SHA256은 바꾸지 않았다. 수정 후 8곡 파일 SHA256 전체가 최초 고정값과 일치했다.


## FIX-A: 추론 전 키트 분류 및 새 선택 규칙

판정 근거는 **키트 이름만**이다. 어쿠스틱 장르/공간/악기 이름은 어쿠스틱으로, 드럼 머신·전자 스타일·Hybrid/Layered·강한 Lo-Fi 가공·내용 불명 Custom 이름은 보수적으로 전자(평가 제외)로 분류한다. 전자 분류는 실제 파형 판별이 아니라 이름 기반 선정에서 제외한다는 뜻이다. 예측·캐시·F1은 분류 및 곡 선정에 사용하지 않는다. 아래 43개 전체 목록을 먼저 커밋한 뒤에만 곡을 선택한다.

| 키트 이름 (메타데이터 원문) | 분류 | 이름 기반 근거 |
|---|---|---|
| 60s Rock | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| 808 Simple | 전자 | 드럼 머신 |
| 909 Simple | 전자 | 드럼 머신 |
| Acoustic Kit | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Alternative (METAL) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Alternative (Rock) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Arena Stage | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Big Room (Layered) | 전자 | Layered 명시 |
| Bigga Bop (Jazz) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Cassette (Lo-Fi Compress) | 전자 | Lo-Fi 가공 명시 |
| Classic Rock | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| ClassicMetal (80s-90s) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Compact Lite (w/ Tambourine HH) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Custom1 | 전자 | 이름으로 어쿠스틱 판별 불가 |
| Custom2 | 전자 | 이름으로 어쿠스틱 판별 불가 |
| Custom3 | 전자 | 이름으로 어쿠스틱 판별 불가 |
| Dark Hybrid | 전자 | Hybrid 명시 |
| Deep Daft | 전자 | 전자 댄스 스타일 |
| Dry & Heavy (Folk Rock) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Ele-Drum | 전자 | 전자 드럼 명시 |
| Fat Rock (Power Toms) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Funk Rock | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Heavy Metal | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Jazz | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Jazz Funk | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| JingleStacks (2nd Hi-Hat) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Live Fusion | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Live Rock | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Modern Funk | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| More Cowbell (Pop-Rock) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Nu RNB | 전자 | 전자 RNB 스타일 |
| Pop-Rock (Studio) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Raw Dnb (Layered Hybrid) | 전자 | Layered Hybrid 명시 |
| Rockin Gate (80s) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Second Line | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Shuffle (Blues) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Speed Metal | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Studio (Live Room) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Super Boom (Layered) | 전자 | Layered 명시 |
| Tight Prog | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Unplugged | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| Warmer Funk | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |
| West Coast (FUNK) | 어쿠스틱 | 어쿠스틱 악기·장르·공간 이름 |

어쿠스틱 30종에서 `SHA256('ROUND-01:' + kit_name)` 오름차순 첫 5키트를 고정한다. 곡 순서는 기존과 같은 `SHA256('ROUND-01:' + audio_filename)`이며 공식 test split·4/4만 사용한다. 먼저 키트당 서로 다른 연주 4곡(전체에서도 연주 중복 없이)을 고른다. 이후 같은 곡 순서에서 G7 정답 30타격 미만인 악기에 타격을 보충하는 후보만 추가한다. 이 보충은 기존과 같이 키트 변형의 동일 연주를 허용하고 정답 MIDI만 확인한다. 예측을 가져오는 코드는 선택기에 없다.

기존 manifest·정답·평가 결과는 `drums_only_v1`, `band_mix_v1`로 보존한다. 기존 정답 매핑만 수정한 동일 음원 비교는 `drums_only_v1_remapped`, `band_mix_v1_remapped`로 별도 보존한다. 새 `drums_only`, `band_mix` manifest 및 정답을 커밋하기 전에는 새 세트 추론을 하지 않는다. 밴드 세트는 새 frozen drums_only 목록에서 10초 이상 첫 8개 고유 연주로 재생성한다. 합성 gain·renderer·지연 보정은 기존과 동일하다.

velocity ≥32 참고 수치는 정답만 해당 세기로 필터하고 **예측은 모두 유지**해 동일 1:1·±50ms로 별도 집계한다. 약한 타격과 일치하는 예측도 참고 집계에서는 FP가 될 수 있다. 이 수치는 게이트/곡 선택/임계값에 영향을 주지 않는다. 게이트는 모든 정답 타격으로 판정한다.

새 FIX-A 합성 렌더는 원본 Roland MIDI의 pitch만 `EGMD_PITCH -> INSTRUMENTS.gm`으로 변환한 복사본을 사용한다. 정답은 원본 MIDI에서 EGMD_PITCH로 만들고 onset·velocity는 보존한다. v1 원음은 그대로 남긴다.
