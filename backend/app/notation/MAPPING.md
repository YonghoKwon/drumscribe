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
| 45 | Mid tom | 미드 탐, D5, 보통 |
| 46 | Crash | 크래시, A5, x |
| 47 | High tom | 하이 탐, E5, 보통 |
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

평가 정답 GM 매핑은 `GM_PITCH`로 별도 관리한다. GM 41/43/45→floor tom, 47/48→mid tom, 50→high tom. 49/57→crash, 51/59→ride, 53→ride bell이다. G3/G4는 kick, snare(+side stick), hat(closed+open+pedal)로 묶는다. G7 탐은 3종을 묶고 개별 탐도 별도 보고한다. 모델의 ride 병합 정책에 따라 G7 ride 정답에는 ride bell을 포함한다. 이 매핑은 평가 이전에 고정한다.

표기 좌표는 타악기 오선의 표시용 음 높이이며 실제 조율 피치가 아니다. 모든 note에는 unpitched 표시와 GM percussion MIDI instrument를 쓴다.
