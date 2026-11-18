# ROUND-16B 검증 결과

개발 MS4에서는 달춤이 103/136에서 136/136으로 개선됐다. Love는 97/98이지만 자동 확정 오답이 1건이고, Peachy는 164/172와 자동 확정 오답 2건이다. 처음 본 MS3 2차 확인곡은 세 곡 모두 마디 진행을 맞췄지만 기보 일치율 95%에 이르지 못했다.

| 게이트 | 판정 | 측정 결과 |
|---|---|---|
| G1 | FAIL | Python 152 통과, 자산 누락 6 실패, 라이선스 제약 3 제외. Node 8/8. 기존 출력 차이는 아래 회귀 표에 기록했다. |
| D1 | FAIL | P1 6/6. 곡별 기보 98%와 자동 확정 오답 0을 함께 만족한 곡 4/6. |
| D2 | FAIL | 1차 MS3 세 곡 모두 98%·자동 확정 오답 0을 함께 충족하지 못했다. 기존 18판본은 제공 필드 대조 1,935/2,136, 부분 대조에서도 자동 확정 불일치 97건. |
| D3 | FAIL (수량) | 확인곡 제외 후 67개의 PDF 전부 가져오기 성공. 길이 불일치·무효 21마디 중 검토 누락 0. 지정한 70개에 3개 부족하다. |
| H1 | FAIL | P1 3/3, 기보 95% 이상 0/3. 자동 확정 오답 19건. |
| B3 | PASS | 기존 변형 검출 4/5 유지. 기존과 같은 MS4 6곡의 기보 일치 원본 중 경고 25/578 (4.33%). 1차 MS3 포함 27/890 (3.03%). |
| V1 | PASS | 393px, PDF 3곡·12마디. 업로드, 킷 저장, 원본과 기보 대조·약자 토글, 확정·새로고침, 연주 기준 등록·열기 성공. JS 예외 0. |

## 고정과 확인 1회

구현·비교기·테스트 커밋은 `947a4e929a9ff341af3faa6dc05f61ffe952f7fb` (09:14:11 KST)이다. PREP 완료는 09:11:11이다. 두 조건 충족 후 2차 목록과 서명 정답을 열었다. PREP 표식은 정답 JSON을 서명하고 그 JSON의 `source_pdf.sha256`이 PDF를 서명한다. 로컬 실행 어댑터가 이 두 단계의 해시를 확인해 고정 실행기에 전달했다. 배타적 시작 기록은 09:14:42이다. PDF마다 한 번 가져와 고정 비교기를 한 번 실행했다. 이후 표는 저장된 판정의 집계다.

| 2차 확인곡 | P1 | 연주 일치 | 기보 일치 | 기보율 | 자동 확정 오답 / 비교 불가 |
|---|---|---:|---:|---:|---:|
| 너에게 닿기를 Lv2 | 일치 | 66/79 | 66/79 | 83.54% | 2 / 0 |
| Hi Bully Lv3 | 일치 | 67/82 | 61/82 | 74.39% | 12 / 0 |
| 아니 근데 진짜 Lv3 | 일치 | 135/137 | 126/137 | 91.97% | 5 / 0 |

## 비교기와 정규화

개발 정답 27파일의 배열·객체 경로, 필드 형식과 고유 원시값을 추출했다. [파일별 경로 수](../../../var/qa/round16b/schema-files.json) · [필드·값 전수 목록 JSONL gzip](../../../var/qa/round16b/schema-values.jsonl.gz)

| 대상 | 정답·판독 표기 → 비교 기준 |
|---|---|
| 마디 | source_bar는 0번 못갖춘마디를 포함한 기보 순번으로 대응한다. play_order의 매 방문에서 순번·박자·내용을 대조하고 긴 쪽 길이를 분모로 쓴다. P1은 첫 BPM, 전개 순서와 길이, 각 방문 박자표·BPM을 모두 요구한다. |
| 명목 시작 | nominal·nominal_start·beat_fraction은 0부터 센 4분음표 단위 분수. written_tick·tick은 4로 나눈다. 새 채점은 분수 문자열·정수로 계산하며 판독의 부동소수 tick을 명목 시작으로 사용하지 않는다. performed_beat·played_start·초 단위 영상 동기는 명목 시점과 별도다. |
| 오선·성부 | 맨 아랫줄 0, 위로 반 줄당 +1. 판독 source_step은 8 − source_step, staff_offset은 그대로. 구형 source_lane은 E4=0, F4=1부터 B5=11. 성부 1=up, 2=down. |
| 머리 | 0xe0a4·normal → filled_oval, 0xe0a9 → x, 0xe0b3·circle-x → circled_x, 0xe0db → diamond, 0xe0cf·slash → slashed_filled_oval, 0xe0a2/a3·whole → open_oval, 0xe0be/bf → triangle. |
| 악기 | 킥→kick, 스네어·림샷→snare(빗금 머리도 대조), 림 클릭·크로스스틱·크로스스틱 후보→side_stick. 하이·미드/미들·플로어 탐→high/mid/floor_tom. 하이햇·닫힌/오픈/페달 하이햇→closed/open/pedal_hat. 라이드→ride, 라이드 컵/벨→ride_bell, 크래시→crash, 스플래시→splash, 차이나→china. |
| 악기 복수 해석 | 「크래시 또는 라이드/오픈 하이햇」을 후보 집합으로 보존한다. 같은 시점 중복 머리를 일대일로 배정해 후보로 설명 가능한 경우에도 단일 악기 확정 점수를 주지 않는다. 후보와 무관하게 확정 가능한 음가·표지 오류는 오답으로 센다. |
| 음가·기보형 | written_beats·duration_quarters와 기보형을 함께 비교한다. dotted와 점 수, eighth (3:2)·triplet eighth, quarter (3:2), 16th (6:4)를 구별한다. grace eighth는 eighth와 본음 연결로 분해한다. |
| 꾸밈음·표지 | grace_to의 본음 높이·명목 시점·성부, 괄호 parenthesized/ghost, 붙임줄 시작·계속·끝, +·○·>·L·R 및 트레몰로 횟수를 대조한다. slashed grace가 꾸밈음과 본음에 중복 기재된 경우 같은 연결에 한 번 계상한다. 기하에서 실제 빗금을 읽어야 표지 일치다. |
| 비교 범위 | 연주 일치에는 위치·악기·명목 시작·꾸밈음 연결·괄호를 요구한다. 기보 일치는 여기에 머리·성부·음가·기보형·붙임줄·표지를 더한다. 타격의 중복 수를 보존한다. 페이지 좌표·판독 상태·출처·검수 메모는 근거로 보존한다. 독립 쉼표·다이내믹·페이지 배치 전체의 동형성을 측정한 값은 아니다. |

## ROUND-16 저장본 재집계와 개발 결과

아래 분모는 펼친 방문 수다. 옛 결과의 연주·기보 분리는 제공되지 않아 당시 완전 일치를 그대로 병기했다. 옛 저장본에 독립 빗금 증거가 없는 경우 새 비교기에서는 불일치로 남는다. 우측 자동 확정 열은 기보가 틀린 방문과 후보 해석으로 확정할 수 없는 방문을 구분한다.

| 개발 곡 | ROUND-16 당시 | 저장본 연주 / 기보 | 고정본 연주 / 기보 | 기보율 | 자동 확정 오답 / 비교 불가 |
|---|---:|---:|---:|---:|---:|
| 그대만 있다면 | 70/70 | 70 / 67/70 | 70 / 70/70 | 100.00% | 0 / 0 |
| 사랑하긴 했었나요 | 72/72 | 72 / 72/72 | 72 / 72/72 | 100.00% | 0 / 0 |
| 시작 | 87/88 | 87 / 87/88 | 87 / 87/88 | 98.86% | 0 / 0 |
| Love is a magic | 77/98 | 88 / 76/98 | 97 / 97/98 | 98.98% | 1 / 0 |
| Peachy | 155/172 | 157 / 156/172 | 164 / 164/172 | 95.35% | 2 / 0 |
| 달춤 | 103/136 | 105 / 103/136 | 136 / 136/136 | 100.00% | 0 / 0 |
| 축배 Lv3 | 89/169 | 162 / 144/169 | 166 / 166/169 | 98.22% | 2 / 0 |
| 고민중독 Lv3 | 81/129 | 82 / 81/129 | 82 / 82/129 | 63.57% | 0 / 45 |
| 사건의 지평선 Lv2 | 61/120 | 64 / 60/120 | 64 / 64/120 | 53.33% | 0 / 56 |

## 개발 원본의 불일치와 그림 근거

아래 마디 번호는 PDF에서 잘라 낸 원본 그림이다. 첫 차이가 난 필드로 한 번 분류했다. 복수 해석과 확정 오답을 더해 오답률로 해석할 수 없다.

| 곡 | 최초 차이 | 마디 수 | 인쇄 마디·그림 |
|---|---|---:|---|
| 사건의 지평선 Lv2 | 악기 복수 해석 | 56 | [10](../../../var/qa/round16b/crops/sageon2-10.png), [18](../../../var/qa/round16b/crops/sageon2-18.png), [26](../../../var/qa/round16b/crops/sageon2-26.png), [27](../../../var/qa/round16b/crops/sageon2-27.png), [28](../../../var/qa/round16b/crops/sageon2-28.png), [29](../../../var/qa/round16b/crops/sageon2-29.png), [32](../../../var/qa/round16b/crops/sageon2-32.png), [35](../../../var/qa/round16b/crops/sageon2-35.png), [36](../../../var/qa/round16b/crops/sageon2-36.png), [38](../../../var/qa/round16b/crops/sageon2-38.png), [39](../../../var/qa/round16b/crops/sageon2-39.png), [40](../../../var/qa/round16b/crops/sageon2-40.png), [43](../../../var/qa/round16b/crops/sageon2-43.png), [44](../../../var/qa/round16b/crops/sageon2-44.png), [45](../../../var/qa/round16b/crops/sageon2-45.png), [46](../../../var/qa/round16b/crops/sageon2-46.png), [47](../../../var/qa/round16b/crops/sageon2-47.png), [48](../../../var/qa/round16b/crops/sageon2-48.png), [49](../../../var/qa/round16b/crops/sageon2-49.png), [52](../../../var/qa/round16b/crops/sageon2-52.png), [53](../../../var/qa/round16b/crops/sageon2-53.png), [54](../../../var/qa/round16b/crops/sageon2-54.png), [55](../../../var/qa/round16b/crops/sageon2-55.png), [57](../../../var/qa/round16b/crops/sageon2-57.png), [63](../../../var/qa/round16b/crops/sageon2-63.png), [66](../../../var/qa/round16b/crops/sageon2-66.png), [67](../../../var/qa/round16b/crops/sageon2-67.png), [68](../../../var/qa/round16b/crops/sageon2-68.png), [69](../../../var/qa/round16b/crops/sageon2-69.png), [70](../../../var/qa/round16b/crops/sageon2-70.png), [71](../../../var/qa/round16b/crops/sageon2-71.png), [74](../../../var/qa/round16b/crops/sageon2-74.png), [75](../../../var/qa/round16b/crops/sageon2-75.png), [76](../../../var/qa/round16b/crops/sageon2-76.png), [77](../../../var/qa/round16b/crops/sageon2-77.png), [78](../../../var/qa/round16b/crops/sageon2-78.png), [79](../../../var/qa/round16b/crops/sageon2-79.png), [80](../../../var/qa/round16b/crops/sageon2-80.png), [83](../../../var/qa/round16b/crops/sageon2-83.png), [84](../../../var/qa/round16b/crops/sageon2-84.png), [85](../../../var/qa/round16b/crops/sageon2-85.png), [86](../../../var/qa/round16b/crops/sageon2-86.png), [92](../../../var/qa/round16b/crops/sageon2-92.png), [95](../../../var/qa/round16b/crops/sageon2-95.png), [96](../../../var/qa/round16b/crops/sageon2-96.png), [99](../../../var/qa/round16b/crops/sageon2-99.png), [100](../../../var/qa/round16b/crops/sageon2-100.png), [101](../../../var/qa/round16b/crops/sageon2-101.png), [102](../../../var/qa/round16b/crops/sageon2-102.png), [103](../../../var/qa/round16b/crops/sageon2-103.png), [104](../../../var/qa/round16b/crops/sageon2-104.png), [105](../../../var/qa/round16b/crops/sageon2-105.png), [108](../../../var/qa/round16b/crops/sageon2-108.png), [109](../../../var/qa/round16b/crops/sageon2-109.png), [110](../../../var/qa/round16b/crops/sageon2-110.png), [111](../../../var/qa/round16b/crops/sageon2-111.png) |
| 고민중독 Lv3 | 악기 복수 해석 | 46 | [3](../../../var/qa/round16b/crops/gomin3-3.png), [7](../../../var/qa/round16b/crops/gomin3-7.png), [9](../../../var/qa/round16b/crops/gomin3-9.png), [10](../../../var/qa/round16b/crops/gomin3-10.png), [11](../../../var/qa/round16b/crops/gomin3-11.png), [14](../../../var/qa/round16b/crops/gomin3-14.png), [15](../../../var/qa/round16b/crops/gomin3-15.png), [19](../../../var/qa/round16b/crops/gomin3-19.png), [23](../../../var/qa/round16b/crops/gomin3-23.png), [27](../../../var/qa/round16b/crops/gomin3-27.png), [31](../../../var/qa/round16b/crops/gomin3-31.png), [34](../../../var/qa/round16b/crops/gomin3-34.png), [35](../../../var/qa/round16b/crops/gomin3-35.png), [39](../../../var/qa/round16b/crops/gomin3-39.png), [43](../../../var/qa/round16b/crops/gomin3-43.png), [47](../../../var/qa/round16b/crops/gomin3-47.png), [49](../../../var/qa/round16b/crops/gomin3-49.png), [51](../../../var/qa/round16b/crops/gomin3-51.png), [55](../../../var/qa/round16b/crops/gomin3-55.png), [57](../../../var/qa/round16b/crops/gomin3-57.png), [58](../../../var/qa/round16b/crops/gomin3-58.png), [60](../../../var/qa/round16b/crops/gomin3-60.png), [64](../../../var/qa/round16b/crops/gomin3-64.png), [68](../../../var/qa/round16b/crops/gomin3-68.png), [72](../../../var/qa/round16b/crops/gomin3-72.png), [75](../../../var/qa/round16b/crops/gomin3-75.png), [76](../../../var/qa/round16b/crops/gomin3-76.png), [80](../../../var/qa/round16b/crops/gomin3-80.png), [84](../../../var/qa/round16b/crops/gomin3-84.png), [88](../../../var/qa/round16b/crops/gomin3-88.png), [90](../../../var/qa/round16b/crops/gomin3-90.png), [92](../../../var/qa/round16b/crops/gomin3-92.png), [95](../../../var/qa/round16b/crops/gomin3-95.png), [96](../../../var/qa/round16b/crops/gomin3-96.png), [98](../../../var/qa/round16b/crops/gomin3-98.png), [99](../../../var/qa/round16b/crops/gomin3-99.png), [101](../../../var/qa/round16b/crops/gomin3-101.png), [106](../../../var/qa/round16b/crops/gomin3-106.png), [110](../../../var/qa/round16b/crops/gomin3-110.png), [114](../../../var/qa/round16b/crops/gomin3-114.png), [118](../../../var/qa/round16b/crops/gomin3-118.png), [120](../../../var/qa/round16b/crops/gomin3-120.png), [122](../../../var/qa/round16b/crops/gomin3-122.png), [126](../../../var/qa/round16b/crops/gomin3-126.png), [128](../../../var/qa/round16b/crops/gomin3-128.png), [129](../../../var/qa/round16b/crops/gomin3-129.png) |
| Peachy | 악기 | 4 | [53](../../../var/qa/round16b/crops/peachy-53.png), [56](../../../var/qa/round16b/crops/peachy-56.png), [121](../../../var/qa/round16b/crops/peachy-121.png), [124](../../../var/qa/round16b/crops/peachy-124.png) |
| 축배 Lv3 | 오선 위치·타격 수·시작 | 3 | [105](../../../var/qa/round16b/crops/chukbae3-105.png), [112](../../../var/qa/round16b/crops/chukbae3-112.png), [117](../../../var/qa/round16b/crops/chukbae3-117.png) |
| Peachy | 오선 위치·타격 수·시작 | 2 | [84](../../../var/qa/round16b/crops/peachy-84.png), [88](../../../var/qa/round16b/crops/peachy-88.png) |
| 시작 | 악기 | 1 | [86](../../../var/qa/round16b/crops/sijak-86.png) |
| Love is a magic | 오선 위치·타격 수·시작 | 1 | [94](../../../var/qa/round16b/crops/love-94.png) |
| 고민중독 Lv3 | 붙임줄·표지 | 1 | [100](../../../var/qa/round16b/crops/gomin3-100.png) |

**정답 오류 의심.** Love 94의 첫 두 8분음표에서 아래쪽 킥 머리는 첫 열에만 보인다. 정답은 두 번째 열에도 킥을 요구한다. Peachy 84·88의 연속 8분음표 중 두 번째 열은 아래쪽 머리만 보이지만 정답은 그 시점에 닫힌 하이햇을 요구한다. 축배 105의 두 낮은 머리는 스네어보다 아래에 있고, 112의 두 번째 동시음 위쪽 머리는 첫 동시음 위쪽 머리와 같은 높이다. 정답의 스네어 배정과 충돌한다. 네 패턴 모두 판정을 그대로 유지했다. [Love 94](../../../var/qa/round16b/crops/love-94.png) · [Peachy 84](../../../var/qa/round16b/crops/peachy-84.png) · [축배 105](../../../var/qa/round16b/crops/chukbae3-105.png) · [축배 112](../../../var/qa/round16b/crops/chukbae3-112.png)

Peachy의 높은 ×를 구형 기본 킷은 차이나로 배정하고 정답은 크래시로 기록했다. 그림만으로 악기 이름을 단정하기 어려워 확인 필요로 남겼다. 축배 117은 셋잇단과 작은 음표가 섞인 마디에서 길이가 틀려 확인 필요다.

## 기존 MS3 18판본과 회귀

구형 정답은 판본별 필드가 다르다. 사건 시점·악기만 있는 판본에서 기보 완전 일치를 증명할 수 없다. 아래는 옛 방식의 타격 격자 회귀와 새 분수·제공 필드 비교다. 개화·피차일반은 오선·글리프·음가를, 너를 보내고는 오선·머리·성부·음가·표지를 추가 대조했다. 마디 전체 기보를 제공하지 않는 구형 판본은 D2 기보 통과 판정을 유보했다. 「자동 불일치」는 제공 필드에서 이미 틀렸으나 확인 경고가 없었던 마디다.

| 판본 | ROUND-16 격자 → 고정본 격자 | 제공 필드 일치 | 자동 불일치 | 전에는 맞았던 격자 마디 중 이번 불일치 |
|---|---:|---:|---:|---|
| Shut down Lv1 | 88 → 88/88 | 88/88 | 0 | 없음 |
| Shut down Lv2 | 82 → 82/82 | 82/82 | 0 | 없음 |
| 청록 Lv1 | 88 → 88/88 | 88/88 | 0 | 없음 |
| 청록 Lv2 | 87 → 87/88 | 87/88 | 1 | 없음 |
| 개화 Lv1 | 134 → 134/134 | 134/134 | 0 | 없음 |
| 개화 Lv2 | 134 → 132/134 | 132/134 | 2 | 114, 115 |
| 개화 Lv3 | 132 → 127/134 | 127/134 | 5 | 85, 86, 114, 115, 118 |
| 피차일반 Lv1 | 167 → 167/167 | 167/167 | 0 | 없음 |
| 피차일반 Lv2 | 167 → 167/167 | 167/167 | 0 | 없음 |
| 피차일반 Lv3 | 166 → 167/167 | 167/167 | 0 | 없음 |
| 하마 Lv1 | 135 → 135/149 | 135/149 | 0 | 없음 |
| 하마 Lv2 | 131 → 130/149 | 130/149 | 5 | 67 |
| 하마 Lv3 | 103 → 101/149 | 101/149 | 35 | 67, 149 |
| 오르트구름 Lv1 | 105 → 105/108 | 105/108 | 3 | 없음 |
| 오르트구름 Lv2 | 91 → 96/108 | 96/108 | 12 | 없음 |
| 오르트구름 Lv3 | 73 → 73/108 | 73/108 | 33 | 없음 |
| 너를 보내고 일반판 | 46 → 46/58 | 28/58 | 0 | 없음 |
| 너를 보내고 쉬운판 | 46 → 46/58 | 28/58 | 1 | 없음 |

| 판본 | 최초 차이 | 해당 마디·그림 |
|---|---|---|
| 하마 Lv3 | 명목 시작·악기 (33) | [49](../../../var/qa/round16b/crops/hama-3-text-49.png), [50](../../../var/qa/round16b/crops/hama-3-text-50.png), [51](../../../var/qa/round16b/crops/hama-3-text-51.png), [52](../../../var/qa/round16b/crops/hama-3-text-52.png), [53](../../../var/qa/round16b/crops/hama-3-text-53.png), [54](../../../var/qa/round16b/crops/hama-3-text-54.png), [55](../../../var/qa/round16b/crops/hama-3-text-55.png), [57](../../../var/qa/round16b/crops/hama-3-text-57.png), [58](../../../var/qa/round16b/crops/hama-3-text-58.png), [59](../../../var/qa/round16b/crops/hama-3-text-59.png), [60](../../../var/qa/round16b/crops/hama-3-text-60.png), [61](../../../var/qa/round16b/crops/hama-3-text-61.png), [62](../../../var/qa/round16b/crops/hama-3-text-62.png), [64](../../../var/qa/round16b/crops/hama-3-text-64.png), [99](../../../var/qa/round16b/crops/hama-3-text-99.png), [101](../../../var/qa/round16b/crops/hama-3-text-101.png), [103](../../../var/qa/round16b/crops/hama-3-text-103.png), [105](../../../var/qa/round16b/crops/hama-3-text-105.png), [107](../../../var/qa/round16b/crops/hama-3-text-107.png), [109](../../../var/qa/round16b/crops/hama-3-text-109.png), [110](../../../var/qa/round16b/crops/hama-3-text-110.png), [133](../../../var/qa/round16b/crops/hama-3-text-133.png), [134](../../../var/qa/round16b/crops/hama-3-text-134.png), [135](../../../var/qa/round16b/crops/hama-3-text-135.png), [136](../../../var/qa/round16b/crops/hama-3-text-136.png), [137](../../../var/qa/round16b/crops/hama-3-text-137.png), [139](../../../var/qa/round16b/crops/hama-3-text-139.png), [140](../../../var/qa/round16b/crops/hama-3-text-140.png), [141](../../../var/qa/round16b/crops/hama-3-text-141.png), [142](../../../var/qa/round16b/crops/hama-3-text-142.png), [143](../../../var/qa/round16b/crops/hama-3-text-143.png), [144](../../../var/qa/round16b/crops/hama-3-text-144.png), [146](../../../var/qa/round16b/crops/hama-3-text-146.png) |
| 오르트구름 Lv3 | 타격 수 (22) | [13](../../../var/qa/round16b/crops/oort-3-text-13.png), [14](../../../var/qa/round16b/crops/oort-3-text-14.png), [15](../../../var/qa/round16b/crops/oort-3-text-15.png), [16](../../../var/qa/round16b/crops/oort-3-text-16.png), [17](../../../var/qa/round16b/crops/oort-3-text-17.png), [18](../../../var/qa/round16b/crops/oort-3-text-18.png), [19](../../../var/qa/round16b/crops/oort-3-text-19.png), [20](../../../var/qa/round16b/crops/oort-3-text-20.png), [45](../../../var/qa/round16b/crops/oort-3-text-45.png), [46](../../../var/qa/round16b/crops/oort-3-text-46.png), [47](../../../var/qa/round16b/crops/oort-3-text-47.png), [48](../../../var/qa/round16b/crops/oort-3-text-48.png), [49](../../../var/qa/round16b/crops/oort-3-text-49.png), [50](../../../var/qa/round16b/crops/oort-3-text-50.png), [51](../../../var/qa/round16b/crops/oort-3-text-51.png), [52](../../../var/qa/round16b/crops/oort-3-text-52.png), [59](../../../var/qa/round16b/crops/oort-3-text-59.png), [80](../../../var/qa/round16b/crops/oort-3-text-80.png), [88](../../../var/qa/round16b/crops/oort-3-text-88.png), [89](../../../var/qa/round16b/crops/oort-3-text-89.png), [91](../../../var/qa/round16b/crops/oort-3-text-91.png), [108](../../../var/qa/round16b/crops/oort-3-text-108.png) |
| 너를 보내고 일반판 | 머리·성부·음가·표지 (18) | [3](../../../var/qa/round16b/crops/neoreul-normal-text-3.png), [4](../../../var/qa/round16b/crops/neoreul-normal-text-4.png), [18](../../../var/qa/round16b/crops/neoreul-normal-text-18.png), [22](../../../var/qa/round16b/crops/neoreul-normal-text-22.png), [24](../../../var/qa/round16b/crops/neoreul-normal-text-24.png), [25](../../../var/qa/round16b/crops/neoreul-normal-text-25.png), [27](../../../var/qa/round16b/crops/neoreul-normal-text-27.png), [28](../../../var/qa/round16b/crops/neoreul-normal-text-28.png), [37](../../../var/qa/round16b/crops/neoreul-normal-text-37.png), [42](../../../var/qa/round16b/crops/neoreul-normal-text-42.png), [45](../../../var/qa/round16b/crops/neoreul-normal-text-45.png), [46](../../../var/qa/round16b/crops/neoreul-normal-text-46.png), [48](../../../var/qa/round16b/crops/neoreul-normal-text-48.png), [49](../../../var/qa/round16b/crops/neoreul-normal-text-49.png), [50](../../../var/qa/round16b/crops/neoreul-normal-text-50.png), [54](../../../var/qa/round16b/crops/neoreul-normal-text-54.png), [56](../../../var/qa/round16b/crops/neoreul-normal-text-56.png), [58](../../../var/qa/round16b/crops/neoreul-normal-text-58.png) |
| 너를 보내고 쉬운판 | 머리·성부·음가·표지 (18) | [3](../../../var/qa/round16b/crops/neoreul-easy-text-3.png), [4](../../../var/qa/round16b/crops/neoreul-easy-text-4.png), [18](../../../var/qa/round16b/crops/neoreul-easy-text-18.png), [22](../../../var/qa/round16b/crops/neoreul-easy-text-22.png), [24](../../../var/qa/round16b/crops/neoreul-easy-text-24.png), [25](../../../var/qa/round16b/crops/neoreul-easy-text-25.png), [27](../../../var/qa/round16b/crops/neoreul-easy-text-27.png), [28](../../../var/qa/round16b/crops/neoreul-easy-text-28.png), [37](../../../var/qa/round16b/crops/neoreul-easy-text-37.png), [42](../../../var/qa/round16b/crops/neoreul-easy-text-42.png), [45](../../../var/qa/round16b/crops/neoreul-easy-text-45.png), [46](../../../var/qa/round16b/crops/neoreul-easy-text-46.png), [48](../../../var/qa/round16b/crops/neoreul-easy-text-48.png), [49](../../../var/qa/round16b/crops/neoreul-easy-text-49.png), [50](../../../var/qa/round16b/crops/neoreul-easy-text-50.png), [54](../../../var/qa/round16b/crops/neoreul-easy-text-54.png), [56](../../../var/qa/round16b/crops/neoreul-easy-text-56.png), [58](../../../var/qa/round16b/crops/neoreul-easy-text-58.png) |
| 하마 Lv2 | 악기 (15) | [40](../../../var/qa/round16b/crops/hama-2-text-40.png), [67](../../../var/qa/round16b/crops/hama-2-text-67.png), [99](../../../var/qa/round16b/crops/hama-2-text-99.png), [100](../../../var/qa/round16b/crops/hama-2-text-100.png), [101](../../../var/qa/round16b/crops/hama-2-text-101.png), [102](../../../var/qa/round16b/crops/hama-2-text-102.png), [103](../../../var/qa/round16b/crops/hama-2-text-103.png), [104](../../../var/qa/round16b/crops/hama-2-text-104.png), [105](../../../var/qa/round16b/crops/hama-2-text-105.png), [107](../../../var/qa/round16b/crops/hama-2-text-107.png), [108](../../../var/qa/round16b/crops/hama-2-text-108.png), [109](../../../var/qa/round16b/crops/hama-2-text-109.png), [110](../../../var/qa/round16b/crops/hama-2-text-110.png), [111](../../../var/qa/round16b/crops/hama-2-text-111.png), [112](../../../var/qa/round16b/crops/hama-2-text-112.png) |
| 하마 Lv1 | 악기 (14) | [99](../../../var/qa/round16b/crops/hama-1-text-99.png), [100](../../../var/qa/round16b/crops/hama-1-text-100.png), [101](../../../var/qa/round16b/crops/hama-1-text-101.png), [102](../../../var/qa/round16b/crops/hama-1-text-102.png), [103](../../../var/qa/round16b/crops/hama-1-text-103.png), [104](../../../var/qa/round16b/crops/hama-1-text-104.png), [105](../../../var/qa/round16b/crops/hama-1-text-105.png), [106](../../../var/qa/round16b/crops/hama-1-text-106.png), [107](../../../var/qa/round16b/crops/hama-1-text-107.png), [108](../../../var/qa/round16b/crops/hama-1-text-108.png), [109](../../../var/qa/round16b/crops/hama-1-text-109.png), [110](../../../var/qa/round16b/crops/hama-1-text-110.png), [111](../../../var/qa/round16b/crops/hama-1-text-111.png), [112](../../../var/qa/round16b/crops/hama-1-text-112.png) |
| 하마 Lv3 | 타격 수 (10) | [39](../../../var/qa/round16b/crops/hama-3-text-39.png), [41](../../../var/qa/round16b/crops/hama-3-text-41.png), [96](../../../var/qa/round16b/crops/hama-3-text-96.png), [100](../../../var/qa/round16b/crops/hama-3-text-100.png), [102](../../../var/qa/round16b/crops/hama-3-text-102.png), [104](../../../var/qa/round16b/crops/hama-3-text-104.png), [108](../../../var/qa/round16b/crops/hama-3-text-108.png), [114](../../../var/qa/round16b/crops/hama-3-text-114.png), [148](../../../var/qa/round16b/crops/hama-3-text-148.png), [149](../../../var/qa/round16b/crops/hama-3-text-149.png) |
| 너를 보내고 일반판 | 악기 (9) | [29](../../../var/qa/round16b/crops/neoreul-normal-text-29.png), [30](../../../var/qa/round16b/crops/neoreul-normal-text-30.png), [31](../../../var/qa/round16b/crops/neoreul-normal-text-31.png), [32](../../../var/qa/round16b/crops/neoreul-normal-text-32.png), [33](../../../var/qa/round16b/crops/neoreul-normal-text-33.png), [34](../../../var/qa/round16b/crops/neoreul-normal-text-34.png), [35](../../../var/qa/round16b/crops/neoreul-normal-text-35.png), [41](../../../var/qa/round16b/crops/neoreul-normal-text-41.png), [57](../../../var/qa/round16b/crops/neoreul-normal-text-57.png) |
| 너를 보내고 쉬운판 | 악기 (9) | [29](../../../var/qa/round16b/crops/neoreul-easy-text-29.png), [30](../../../var/qa/round16b/crops/neoreul-easy-text-30.png), [31](../../../var/qa/round16b/crops/neoreul-easy-text-31.png), [32](../../../var/qa/round16b/crops/neoreul-easy-text-32.png), [33](../../../var/qa/round16b/crops/neoreul-easy-text-33.png), [34](../../../var/qa/round16b/crops/neoreul-easy-text-34.png), [35](../../../var/qa/round16b/crops/neoreul-easy-text-35.png), [41](../../../var/qa/round16b/crops/neoreul-easy-text-41.png), [57](../../../var/qa/round16b/crops/neoreul-easy-text-57.png) |
| 오르트구름 Lv2 | 명목 시작·악기 (8) | [21](../../../var/qa/round16b/crops/oort-2-text-21.png), [23](../../../var/qa/round16b/crops/oort-2-text-23.png), [59](../../../var/qa/round16b/crops/oort-2-text-59.png), [77](../../../var/qa/round16b/crops/oort-2-text-77.png), [79](../../../var/qa/round16b/crops/oort-2-text-79.png), [81](../../../var/qa/round16b/crops/oort-2-text-81.png), [83](../../../var/qa/round16b/crops/oort-2-text-83.png), [88](../../../var/qa/round16b/crops/oort-2-text-88.png) |
| 오르트구름 Lv3 | 악기 (8) | [25](../../../var/qa/round16b/crops/oort-3-text-25.png), [40](../../../var/qa/round16b/crops/oort-3-text-40.png), [53](../../../var/qa/round16b/crops/oort-3-text-53.png), [55](../../../var/qa/round16b/crops/oort-3-text-55.png), [56](../../../var/qa/round16b/crops/oort-3-text-56.png), [57](../../../var/qa/round16b/crops/oort-3-text-57.png), [76](../../../var/qa/round16b/crops/oort-3-text-76.png), [100](../../../var/qa/round16b/crops/oort-3-text-100.png) |
| 개화 Lv3 | 악기 (5) | [85](../../../var/qa/round16b/crops/gaehwa-3-text-85.png), [86](../../../var/qa/round16b/crops/gaehwa-3-text-86.png), [114](../../../var/qa/round16b/crops/gaehwa-3-text-114.png), [115](../../../var/qa/round16b/crops/gaehwa-3-text-115.png), [118](../../../var/qa/round16b/crops/gaehwa-3-text-118.png) |
| 하마 Lv3 | 악기 (5) | [63](../../../var/qa/round16b/crops/hama-3-text-63.png), [67](../../../var/qa/round16b/crops/hama-3-text-67.png), [98](../../../var/qa/round16b/crops/hama-3-text-98.png), [112](../../../var/qa/round16b/crops/hama-3-text-112.png), [145](../../../var/qa/round16b/crops/hama-3-text-145.png) |
| 오르트구름 Lv3 | 명목 시작·악기 (5) | [21](../../../var/qa/round16b/crops/oort-3-text-21.png), [23](../../../var/qa/round16b/crops/oort-3-text-23.png), [27](../../../var/qa/round16b/crops/oort-3-text-27.png), [68](../../../var/qa/round16b/crops/oort-3-text-68.png), [79](../../../var/qa/round16b/crops/oort-3-text-79.png) |
| 하마 Lv2 | 타격 수 (4) | [41](../../../var/qa/round16b/crops/hama-2-text-41.png), [106](../../../var/qa/round16b/crops/hama-2-text-106.png), [113](../../../var/qa/round16b/crops/hama-2-text-113.png), [114](../../../var/qa/round16b/crops/hama-2-text-114.png) |
| 오르트구름 Lv2 | 타격 수 (3) | [27](../../../var/qa/round16b/crops/oort-2-text-27.png), [78](../../../var/qa/round16b/crops/oort-2-text-78.png), [82](../../../var/qa/round16b/crops/oort-2-text-82.png) |
| 너를 보내고 일반판 | 명목 시작·악기 (3) | [2](../../../var/qa/round16b/crops/neoreul-normal-text-2.png), [26](../../../var/qa/round16b/crops/neoreul-normal-text-26.png), [36](../../../var/qa/round16b/crops/neoreul-normal-text-36.png) |
| 너를 보내고 쉬운판 | 명목 시작·악기 (3) | [2](../../../var/qa/round16b/crops/neoreul-easy-text-2.png), [26](../../../var/qa/round16b/crops/neoreul-easy-text-26.png), [36](../../../var/qa/round16b/crops/neoreul-easy-text-36.png) |
| 개화 Lv2 | 악기 (2) | [114](../../../var/qa/round16b/crops/gaehwa-2-text-114.png), [115](../../../var/qa/round16b/crops/gaehwa-2-text-115.png) |
| 개화 Lv3 | 타격 수 (2) | [49](../../../var/qa/round16b/crops/gaehwa-3-text-49.png), [106](../../../var/qa/round16b/crops/gaehwa-3-text-106.png) |
| 오르트구름 Lv1 | 명목 시작·악기 (2) | [21](../../../var/qa/round16b/crops/oort-1-text-21.png), [23](../../../var/qa/round16b/crops/oort-1-text-23.png) |
| 청록 Lv2 | 타격 수 (1) | [87](../../../var/qa/round16b/crops/cheongrok-2-text-87.png) |
| 오르트구름 Lv1 | 악기 (1) | [92](../../../var/qa/round16b/crops/oort-1-text-92.png) |
| 오르트구름 Lv2 | 악기 (1) | [40](../../../var/qa/round16b/crops/oort-2-text-40.png) |

하마 Lv1은 다른 구절에서 높이가 바뀐 ×가 오선 맨 윗줄에서 반복된다. 글자로 라이드를 지정하지 않아 악기를 묻고 해당 마디에 경고를 남긴다. 오르트구름 Lv3 13에서는 정답의 정박 하이햇과 인쇄된 × 열의 위치가 다르다. 악기 차이·시점 차이를 임의로 보정하지 않았다. [하마 Lv1 99](../../../var/qa/round16b/crops/hama-1-text-99.png) · [오르트구름 Lv3 13](../../../var/qa/round16b/crops/oort-3-text-13.png)

해시 기준 입력 36/36개가 기존 회귀 입력과 동일했다. R14 고정 판독 해시와 동일한 출력은 15/36개다. ROUND-16과 직접 비교 가능한 18판본의 타격 격자에서 기존 일치를 잃은 마디 10개, 새로 맞은 마디 6개다. 하마 Lv3 149에는 앞 마디에서 원 안 ×로 들어오는 곡선이 보여 새 타격 여부에 경고를 남겼다. 개화 Lv2 114에는 아래쪽 다른 오선의 지시가 함께 나타나며 구절의 악기 배정이 여전히 불안정하다. 의도하지 않은 출력 변경 0은 입증되지 않았다. [하마 Lv3 149](../../../var/qa/round16b/crops/hama-3-text-149.png) · [개화 Lv2 114](../../../var/qa/round16b/crops/gaehwa-2-text-114.png)

## 판독 규칙·검증 경계

- 인접 두 높이의 심벌 머리가 같은 기둥 양쪽에 실제로 닿으면 한 열로 묶는다. 사건의 지평선 26~29의 명목 시작·머리 수 차이가 해소됐다. 독립 악기를 지정할 수 없는 원본은 분모에 남겼다.
- 열림·닫힘 표지는 오선 간격과 기보 열로 소유 음표를 찾는다. 동시에 인쇄된 ○와 +는 확인 경고를 낸다. 킥 단독 열의 +, 페달 하이햇, 동시 라이드·하이햇에서 위치를 보존한다. 구절 지시보다 원 안 ×의 개별 표기를 우선한다.
- 셈여림 악센트는 같은 열에서 표지와 가까운 머리에 붙인다. 독립 R/L과 악기 이름의 글자를 구별한다. 기둥을 가로지르는 빗금은 꾸밈음과 연결하고, 기둥 중간의 채운 짧은 다각형은 트레몰로 횟수로 센다.
- 하이햇 지시는 문자 위치와 가까운 실제 열에서 시작한다. 단락 제목에 붙은 지시는 단락 첫 음에 적용한다. 무음·킥만 있는 구간과 필인, 두 번째 엔딩의 분기 전 상태를 반영한다. 마디선을 가로지르는 곡선은 같은 높이의 앞 음 끝과 다음 음 시작을 확인한 후 붙임줄로 연결한다.
- 곡명·절대 페이지 좌표·특정 마디 번호를 판독 분기에 사용하지 않았다. 원본 PDF, 정답, 마디 그림, 판독 JSON은 저장소에 커밋하지 않았다.
- 폴더 점검은 2차 확인 원본 파일명 3개를 제외하고 CPU로 실행했다. 7,353방문에서 길이 불일치·무효 21마디, 경고 누락 0이다. 같은 70개 폴더 안에서 제외분을 대신할 별도의 3개는 없었다.
- 정상 경고율은 기보 일치 원본 마디를 한 번씩 센다. 기존 MS4 기준 25/578, v2 개발 9곡 27/890이다. 구형 판본의 제공 필드만 맞은 선별·전개 마디는 별도 105/1,935 (5.43%)이다. 이 부분 집단은 5%를 초과한다. 누락·추가·높이·열 이동 변형은 검출했고 양쪽 괄호 완전 삭제는 검출하지 못했다.
- Python 실패는 E-GMD WAV·MIDI와 band_synthetic_fix_a 음원 누락이다. GPL FFmpeg를 사용하는 E2E 3건은 이전과 같은 범위로 제외했다. 격리 서버와 헤드리스 Chrome의 8850·8851 종료를 확인했다.

[개발 판정](../../../var/qa/round16b/dev.json) · [2차 시작 기록](../../../var/qa/round16b/holdout-start.txt) · [2차 결과](../../../var/qa/round16b/holdout-results.json) · [서명 확인 어댑터](../../../var/qa/round16b/signed_run.py) · [구형 판본별 판정](../../../var/qa/round16b/legacy-detail.json) · [회귀](../../../var/qa/round16b/regression-frozen.json) · [폴더](../../../var/qa/round16b/folder.json) · [테스트](../../../var/qa/round16b/frozen.xml) · [브라우저](../../../var/qa/round16b/browser-final/results.json)
