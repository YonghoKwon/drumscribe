# ADT_STR → 표기 악기 대응

`ADT_PITCH`는 upstream `utils/mapping_utils.py`의 26개 reduced pitch(35~60)를 읽는다. 이 숫자는 GM MIDI가 아니다. 예: 모델 46은 crash이고 GM 46은 open hat이다. 원시 JSON은 모델 pitch와 초 단위 onset을 함께 보존한다. 지원 표기 집합 밖의 타악기도 JSON에 보존하며 악보에서 생략한 수를 표시한다.

| 모델 pitch | 모델 출력 | 표기 |
|---|---|---|
| 35, 36 | Acoustic bass drum / Bass drum 1 | 킥, F4, 보통 음표머리 |
| 37 | Side stick | 림, C5, x |
| 38, 40 | Acoustic / Electric snare | 스네어, C5, 보통 |
| 39 | Hand clap | 표기 집합 밖, JSON 보존 |
| 41 | Floor tom | 플로어 탐, A4, 보통 |
| 42 | Closed hi-hat | 클로즈 하이햇, G5, x |
| 43 | Pedal hi-hat | 페달 하이햇, D4, x |
| 44 | Open hi-hat | 오픈 하이햇, G5, circle-x 및 o |
| 45 | Mid tom | 미들 탐, D5, 보통 |
| 46 | Crash | 크래시, A5, x |
| 47 | High tom | 스몰 탐, E5, 보통 |
| 48 | Ride | 라이드, F5, x |
| 49 | China | 차이나, B5, x |
| 50 | Tambourine | 표기 집합 밖, JSON 보존 |
| 51 | Splash | 스플래시, C6, x |
| 52 | Cowbell | 표기 집합 밖, JSON 보존 |
| 53 | Vibraslap | 표기 집합 밖, JSON 보존 |
| 54 | Congas / Timbales | 표기 집합 밖, JSON 보존 |
| 55 | Shaker | 표기 집합 밖, JSON 보존 |
| 56 | Whistle | 표기 집합 밖, JSON 보존 |
| 57 | Guiro | 표기 집합 밖, JSON 보존 |
| 58 | Claves | 표기 집합 밖, JSON 보존 |
| 59 | Cuica | 표기 집합 밖, JSON 보존 |
| 60 | Triangle | 표기 집합 밖, JSON 보존 |
| 없음 | Ride bell | **미지원**. 원 모델이 ride와 합쳤으므로 별도 추정하지 않는다. 범례에 미지원 표시 |

평가 정답은 E-GMD 전용 `EGMD_PITCH`를 사용한다. `GM_PITCH`는 일반 GM의 독립 대응표이며 E-GMD에 사용하지 않는다. G3/G4는 kick, snare(+side stick), hat(closed+open+pedal)로 묶는다. G7 탐은 3종을 묶고 개별 탐도 별도 보고한다. 모델의 ride 병합 정책에 따라 G7 ride 정답에는 ride bell을 포함한다.

표기 좌표는 타악기 오선의 표시용 음 높이이며 실제 조율 피치가 아니다. 모든 note에는 unpitched 표시와 GM percussion MIDI instrument를 쓴다.


## FIX-A: 공식 Roland 정답 매핑

근거: [GMD 공식 Drum Mapping 표](https://magenta.tensorflow.org/datasets/groove#drum-mapping), [E-GMD 공식 설명](https://magenta.tensorflow.org/datasets/e-gmd#dataset). 원 연주는 TD-11 MIDI이며 E-GMD는 동일 시퀀스를 TD-17의 43개 키트로 재녹음했다. 따라서 GM로 해석하지 않는다. 2026-11-16 확인.

| E-GMD pitch | EGMD_PITCH | 공식 표의 타격 |
|---|---|---|
| 36 | kick | 킥 |
| 37 | side_stick | 스네어 X-stick |
| 38, 40 | snare | 스네어 헤드·림 |
| 48, 50 | high_tom | 탐1 헤드·림 |
| 45, 47 | mid_tom | 탐2 헤드·림 |
| 43, 58 | floor_tom | 탐3 헤드·림 |
| 42, 22 | closed_hat | 클로즈 HH 보우·엣지 |
| 46, 26 | open_hat | 오픈 HH 보우·엣지 |
| 44 | pedal_hat | HH 페달 |
| 49, 55, 57, 52 | crash | 크래시1·2 보우·엣지 |
| 51, 59 | ride | 라이드 보우·엣지 |
| 53 | ride_bell | 라이드 벨 (평가 ride 병합) |

공식 22개 pitch 및 frozen 정답의 원본 MIDI 모든 노트를 테스트한다. 알 수 없는 pitch는 선택기에서 즉시 오류로 중단하며 정답을 조용히 버리지 않는다. 원 onset·velocity는 변경하지 않는다.

새 합성 밴드의 렌더 복사본만 `EGMD_PITCH -> INSTRUMENTS.gm`으로 바꾼다. FluidSynth가 GM 사운드폰트를 사용하므로 22/26이 무음으로 나오거나 58이 다른 타악기로 나는 문제를 방지한다. 원본 Roland MIDI를 해시와 함께 보존하고 동일 MIDI에서 정답을 만든다. v1 원본 음원 및 잘못된 GM 정답은 비교용으로 보존하며 remapped 비교군에서는 정답만 고친다.

## FIX-A: 고정 upstream 26종 한 줄씩 대조

소스: [MappingUtils 고정 파일](https://github.com/pier-maker92/ADT_STR/blob/77dbef225e7029478ebfb916f20c7a00274f0f12/utils/mapping_utils.py). 로컬 소스 HEAD와 SHA 일치 확인. `GM_reduced_name_convention` 26개와 `GM_standard_midi_to_Gm_custom_Mapping`을 직접 대조했다. **26/26 일치, ADT_PITCH 수정 없음.** 라이드 벨은 reduced 48에 병합된다. 아래 모든 행이 일치한다.

| reduced pitch | upstream 이름 | ADT_PITCH | 대조 |
|---|---|---|---|
| 35 | Acoustic Bass Drum | kick | 일치 |
| 36 | Bass Drum 1 | kick | 일치 |
| 37 | Side Stick | side_stick | 일치 |
| 38 | Acoustic Snare | snare | 일치 |
| 39 | Hand Clap | hand_clap | 일치 |
| 40 | Electric Snare | snare | 일치 |
| 41 | Floor Tom | floor_tom | 일치 |
| 42 | Closed Hi Hat | closed_hat | 일치 |
| 43 | Pedal Hi-Hat | pedal_hat | 일치 |
| 44 | Open Hi-Hat | open_hat | 일치 |
| 45 | Mid Tom | mid_tom | 일치 |
| 46 | Crash Cymbal | crash | 일치 |
| 47 | High Tom | high_tom | 일치 |
| 48 | Ride Cymbal | ride | 일치 |
| 49 | Chinese Cymbal | china | 일치 |
| 50 | Tambourine | tambourine | 일치 |
| 51 | Splash Cymbal | splash | 일치 |
| 52 | Cowbell | cowbell | 일치 |
| 53 | Vibraslap | vibraslap | 일치 |
| 54 | Congas & Timbales | congas_timbales | 일치 |
| 55 | Shaker | shaker | 일치 |
| 56 | Whistle | whistle | 일치 |
| 57 | Guiro | guiro | 일치 |
| 58 | Claves | claves | 일치 |
| 59 | Cuica | cuica | 일치 |
| 60 | Triangle | triangle | 일치 |

## ROUND-06: 선택 표기 필드 (ghost / accent / flam / 32분음표)

`write_score`는 이벤트에 아래 선택 필드가 있을 때만 해당 기호를 쓴다. 필드가 없거나 거짓이면 출력은 이전과 바이트 단위로 동일하다(`<divisions>` 4 유지). 필드는 반환되는 `events`에 그대로 전달된다. 오디오에서 언제 표시할지 결정하는 단계는 아직 없다.

| 필드 | MusicXML | 비고 |
|---|---|---|
| `ghost: true` | `<notehead parentheses="yes">` | 악기의 원래 음표머리 모양 유지. **OSMD 2.3.0은 타악기 음표머리 괄호를 그리지 않는다**(탭 악보에서만 읽음). XML은 표준대로 쓴다 |
| `accent: true` | `<notations><articulations><accent/></articulations></notations>` | 오픈 하이햇의 `<technical>`과 같은 `<notations>` 안에 병합. `<beam>`은 항상 `<notations>` 앞 |
| `flam: true` | 본 음표 바로 앞, 같은 성부의 `<grace slash="yes"/>` 8분 꾸밈음 | duration 없음. 마디 길이 검사에서 제외 |
| `subtick: 1` | 해당 16분 칸의 두 번째 32분 위치 | 0 또는 1만 허용. 지원 악기에 `subtick: 1`이 하나라도 있으면 악보 전체가 `<divisions>` 8(마디 = 32)로 쓰이고 32분음표는 3단 빔. 한 음표로 쓸 수 없는 길이는 음표 + 쉼표로 채운다 |

`backend/app/notation/marks.py`의 `derive_marks(events, ghost_below=None, accent_above=None)`는 velocity로 스네어 ghost와 모든 악기 accent를 붙인 사본을 돌려준다. 임계값 기본값은 None(표시 안 함)이며 측정 데이터로 정한 뒤에만 파이프라인에 연결한다. 현재 기본 파이프라인에서는 호출하지 않는다.
