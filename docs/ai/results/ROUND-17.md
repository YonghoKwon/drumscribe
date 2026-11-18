# ROUND-17 벡터 PDF 검증 결과

개발 12곡에서 악보 전체 질문에 정답 기반으로 답한 뒤 펼친 1,352마디 중 1,338마디의 기보가 일치했다(98.96%). 같은 조건에서 기존 MS3 18판본의 제공 필드 일치는 1,969/2,136이다. 확인 3곡은 282/312(90.38%)이고 답변 뒤에도 경고 없는 오답 4마디가 남았다.

| 게이트 | 판정 | 측정값과 기준 |
|---|---|---|
| G1 | FAIL · 자산 누락 | Python 153 통과, 자산 누락 6 실패, 라이선스 제약 3 제외. Node 8/8. 18판본의 ROUND-16B 제공 필드와 기존 타격 격자 모두 새로 틀린 마디 0. |
| Z1 | FAIL | 답변 전 경고 없는 확정 오답 12곡 10, 기존 18판본 90. 12곡에서 경고 없이 복수 해석으로 남은 100건 별도. 답변 후 경고 없는 오답은 각각 13, 102. |
| Z2 | FAIL | 답변 후에도 12곡에서 14방문, 18판본에서 167마디 불일치. 정답 오류 의심은 각각 12방문과 36마디다. 이 밖에도 2방문과 131마디가 남는다. 분모는 전부 유지했다. Hi Bully의 혼합 음가 셋잇단 처리가 남았다. |
| Z3 | FAIL | 12곡 1,338/1,352, 기존 18판본 제공 필드 1,969/2,136. 총 85개 질문을 악보별 한 양식에 묶었다. |
| Z4 | FAIL · 답변 전 | 기보 일치 또는 제공 필드 일치 마디의 답변 전 경고 245/3,093(7.92%), 답변 후 109/3,257(3.35%). 변형 검출 4/5 유지. |
| H1 | FAIL | P1 3/3, 답변 후 곡별 98% 이상 1/3. 자동 확정 오답은 답변 전 40, 답변 후 4. |
| V1 | PASS | 393px에서 실제 개발 PDF 3곡과 12마디. 업로드, 악보 질문 일괄 저장, 대조·약자 켜기와 끄기, 확정·다시 열기, 연주 기준 등록 확인. JS 예외 0. |

## 고정 및 확인 1회

지시서 커밋은 `3940998`, 구현·비교기·실행기·테스트 고정 커밋은 `f85a44128c6e271f089bb243142400d146d25e93`(10:01:33 KST)이다. 별도 세션 PREP는 09:52:56에 완료됐다. 고정 전에는 표식의 존재만 점검했다. 고정 뒤 정답 세 파일의 SHA-256과 그 안의 PDF SHA-256을 확인하고 10:02:26에 배타적 시작 기록을 생성했다. PDF당 한 번 가져왔고 동일 실행에서 답변 전·후를 기록했다. 표는 저장된 결과에서 집계했다. [시작 기록](../../../var/qa/round17/holdout-start.txt) · [고정본 판정](../../../var/qa/round17/holdout-results.json)

| 확인곡 | P1 | 질문 | 답변 전 기보 | 답변 후 기보 | 답변 후 일치율 | 경고 없는 오답 전 → 후 |
|---|---|---|---|---|---|---|
| 불 Lv3 | 일치 | 2 | 119/146 | 119/146 | 81.51% | 1 → 1 |
| 좋은 밤 좋은 꿈 Lv2 | 일치 | 3 | 48/70 | 68/70 | 97.14% | 22 → 2 |
| 야경 Lv2 | 일치 | 4 | 65/96 | 95/96 | 98.96% | 17 → 1 |

불은 답변 뒤에도 표지·붙임줄 23마디와 악기 4마디가 달랐다. 좋은 밤 좋은 꿈은 위치·시작 1마디와 악기 1마디, 야경은 악기 1마디가 남았다.

## 판독과 해석 규칙

- MS3의 위·아래 성부가 섞여 마디 길이가 넘으면 기둥 방향과 쉼표 높이로 독립 재판독한다. 두 성부가 모두 마디 길이를 만족할 때 적용하며, 악센트는 같은 성부·같은 기둥에 연결한다.
- 숫자를 사이에 둔 두 개의 꺾인 경로를 셋잇단 괄호로 읽는다. 작은 꾸밈음을 세지 않고 괄호 속 음표 수를 확인한다. 기둥 가운데를 가로지르는 짧은 채움 경로는 트레몰로 횟수로 보존한다. 붙임줄 양 끝에는 시작과 연속 상태를 기록한다.
- 높은 ×, 원 안 ×, 마름모는 높이·모양별 킷 질문을 만든다. 탐 필인, 새 단락, 하이햇이 쉰 뒤 재진입하는 경우에는 적용 범위를 묻는다. 한 머리의 ○와 +는 인쇄 표지를 둘 다 남기고 타격 상태를 묻는다. 답변은 같은 조건의 모든 마디와 반복 방문에 적용한다.
- 원본 머리·꾸밈음의 소유자 수, 미지 코드점, 미배정 경로, 주인 없는 하이햇 표지, 성부 길이를 점검한다. 둥근 글상자는 내부 문자로, 크레셴도는 한 끝을 공유하는 선 두 개로 확인한다. 해당 질문의 답이 저장되면 그 질문 경고만 해제한다.
- 비교기는 accent와 >를 같은 표지로 읽고, 정답에 별도 필드로 기록된 셋잇단 비율을 기보형에 결합한다. 후보 악기를 제시한 정답은 답한 킷 질문이 해당 높이·시점의 유일한 머리를 가리키고 선택이 후보에 속할 때만 단일 배정으로 비교한다. 위치·음가·붙임줄 등 나머지는 그대로 대조한다.
- 완전 형식의 12곡에서는 같은 높이·명목 시점의 정답 머리로 선택지에 투표한다. 기존 18판본은 제공 필드 일치 마디가 가장 많은 값을 질문별로 순서대로 선택한다. 같은 질문에 마디마다 다른 답을 줄 수 없다. 수치는 정답으로 답을 추정한 실험이며 실제 연주자의 선택은 측정하지 않았다.
- P1은 펼친 마디 순서·길이, 박자표와 템포다. 기보 비교는 타격 머리, 성부·시점·기보 음가·표지·붙임줄 등 비교기가 지원하는 필드 범위다. 독립 쉼표와 모든 레이아웃의 동형성은 미검증이다. 판독 분기에 곡명·특정 마디·절대 페이지 좌표 예외를 넣지 않았다.

## 개발 전체

| 악보 | 질문 수 | 답변 전 일치 | 답변 후 일치 | 펼친 마디 | 자동 오답 전 | 자동 오답 후 |
|---|---|---|---|---|---|---|
| 그대만 있다면 | 3 | 70 | 70 | 70 | 0 | 0 |
| 사랑하긴 했었나요 | 4 | 72 | 72 | 72 | 0 | 0 |
| 시작 | 4 | 87 | 88 | 88 | 0 | 0 |
| Love is a magic | 4 | 97 | 97 | 98 | 1 | 1 |
| Peachy | 5 | 164 | 170 | 172 | 2 | 2 |
| 달춤 | 4 | 136 | 136 | 136 | 0 | 0 |
| 축배 Lv3 | 4 | 167 | 167 | 169 | 1 | 2 |
| 고민중독 Lv3 | 3 | 82 | 129 | 129 | 0 | 0 |
| 사건의 지평선 Lv2 | 3 | 64 | 120 | 120 | 0 | 0 |
| 아니 근데 진짜 Lv3 | 3 | 135 | 136 | 137 | 2 | 1 |
| Hi Bully Lv3 | 6 | 66 | 74 | 82 | 4 | 7 |
| 너에게 닿기를 Lv2 | 3 | 66 | 79 | 79 | 0 | 0 |

| 기존 MS3 | 질문 수 | 제공 필드 일치 전 | 일치 후 | 참조 마디 | 자동 불일치 전 | 자동 불일치 후 |
|---|---|---|---|---|---|---|
| Shut down Lv1 | 1 | 88 | 88 | 88 | 0 | 0 |
| Shut down Lv2 | 4 | 82 | 82 | 82 | 0 | 0 |
| 청록 Lv1 | 1 | 88 | 88 | 88 | 0 | 0 |
| 청록 Lv2 | 1 | 87 | 87 | 88 | 1 | 1 |
| 개화 Lv1 | 3 | 134 | 134 | 134 | 0 | 0 |
| 개화 Lv2 | 5 | 132 | 134 | 134 | 0 | 0 |
| 개화 Lv3 | 5 | 127 | 132 | 134 | 0 | 0 |
| 피차일반 Lv1 | 1 | 167 | 167 | 167 | 0 | 0 |
| 피차일반 Lv2 | 2 | 167 | 167 | 167 | 0 | 0 |
| 피차일반 Lv3 | 2 | 167 | 167 | 167 | 0 | 0 |
| 하마 Lv1 | 1 | 135 | 149 | 149 | 0 | 0 |
| 하마 Lv2 | 2 | 130 | 143 | 149 | 5 | 6 |
| 하마 Lv3 | 2 | 101 | 101 | 149 | 35 | 46 |
| 오르트구름 Lv1 | 2 | 105 | 105 | 108 | 3 | 3 |
| 오르트구름 Lv2 | 2 | 96 | 96 | 108 | 12 | 12 |
| 오르트구름 Lv3 | 2 | 73 | 73 | 108 | 33 | 33 |
| 너를 보내고 일반판 | 1 | 28 | 28 | 58 | 0 | 0 |
| 너를 보내고 쉬운판 | 2 | 28 | 28 | 58 | 1 | 1 |

전후 자동 오답은 해당 시점에 마디 경고가 없고 대조 가능한 필드가 틀린 경우다. 답변으로 킷 경고가 해제된 마디에서 다른 오류가 남으면 답변 후 자동 오답이 증가한다. 기존 MS3의 기보형이나 성부가 생략된 정답은 제공 필드 일치로만 집계했다. [12곡 판정·악보별 답변](../../../var/qa/round17/dev.json) · [18판본 판정·악보별 답변](../../../var/qa/round17/legacy.json)

## 개발 불일치 전수 목록

인쇄 마디 번호를 사용한다. 먼저 ROUND-16B에서 틀렸던 마디와 이번 고정본에서 답하기 전·후의 전체 불일치를 나열한다. 반복 방문이 있으면 위 펼친 마디 수와 다를 수 있다. 이어지는 원인 표에서는 답변 후 남은 마디를 그림에 연결한다.

| 악보 | ROUND-16B 불일치 | 이번 답변 전 | 이번 답변 후 |
|---|---|---|---|
| 그대만 있다면 | 없음 | 없음 | 없음 |
| 사랑하긴 했었나요 | 없음 | 없음 | 없음 |
| 시작 | 86 | 86 | 없음 |
| Love is a magic | 94 | 94 | 94 |
| Peachy | 53, 56, 84, 88, 121, 124 | 53, 56, 84, 88, 121, 124 | 84, 88 |
| 달춤 | 없음 | 없음 | 없음 |
| 축배 Lv3 | 105, 112, 117 | 105, 112 | 105, 112 |
| 고민중독 Lv3 | 3, 7, 9, 10, 11, 14, 15, 19, 23, 27, 31, 34, 35, 39, 43, 47, 49, 51, 55, 57, 58, 60, 64, 68, 72, 75, 76, 80, 84, 88, 90, 92, 95, 96, 98, 99, 100, 101, 106, 110, 114, 118, 120, 122, 126, 128, 129 | 3, 7, 9, 10, 11, 14, 15, 19, 23, 27, 31, 34, 35, 39, 43, 47, 49, 51, 55, 57, 58, 60, 64, 68, 72, 75, 76, 80, 84, 88, 90, 92, 95, 96, 98, 99, 100, 101, 106, 110, 114, 118, 120, 122, 126, 128, 129 | 없음 |
| 사건의 지평선 Lv2 | 10, 18, 26, 27, 28, 29, 32, 35, 36, 38, 39, 40, 43, 44, 45, 46, 47, 48, 49, 52, 53, 54, 55, 57, 63, 66, 67, 68, 69, 70, 71, 74, 75, 76, 77, 78, 79, 80, 83, 84, 85, 86, 92, 95, 96, 99, 100, 101, 102, 103, 104, 105, 108, 109, 110, 111 | 10, 18, 26, 27, 28, 29, 32, 35, 36, 38, 39, 40, 43, 44, 45, 46, 47, 48, 49, 52, 53, 54, 55, 57, 63, 66, 67, 68, 69, 70, 71, 74, 75, 76, 77, 78, 79, 80, 83, 84, 85, 86, 92, 95, 96, 99, 100, 101, 102, 103, 104, 105, 108, 109, 110, 111 | 없음 |
| 아니 근데 진짜 Lv3 | 33, 54, 55, 64, 95, 96, 118, 119, 120, 127, 128 | 33, 64 | 64 |
| Hi Bully Lv3 | 12, 28, 29, 32, 45, 49, 50, 52, 54, 57, 62, 63, 64, 65, 66, 67, 68, 73, 77, 78, 82 | 12, 29, 32, 52, 54, 57, 62, 63, 64, 65, 66, 67, 68, 73, 78, 82 | 54, 57, 62, 63, 64, 73, 78, 82 |
| 너에게 닿기를 Lv2 | 32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 73, 75 | 32, 33, 34, 35, 36, 37, 38, 40, 41, 42, 43, 73, 75 | 없음 |
| Shut down Lv1 | 없음 | 없음 | 없음 |
| Shut down Lv2 | 없음 | 없음 | 없음 |
| 청록 Lv1 | 없음 | 없음 | 없음 |
| 청록 Lv2 | 87 | 87 | 87 |
| 개화 Lv1 | 없음 | 없음 | 없음 |
| 개화 Lv2 | 114, 115 | 114, 115 | 없음 |
| 개화 Lv3 | 49, 85, 86, 106, 114, 115, 118 | 49, 85, 86, 106, 114, 115, 118 | 49, 106 |
| 피차일반 Lv1 | 없음 | 없음 | 없음 |
| 피차일반 Lv2 | 없음 | 없음 | 없음 |
| 피차일반 Lv3 | 없음 | 없음 | 없음 |
| 하마 Lv1 | 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112 | 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112 | 없음 |
| 하마 Lv2 | 40, 41, 67, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114 | 40, 41, 67, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114 | 40, 41, 67, 106, 113, 114 |
| 하마 Lv3 | 39, 41, 49, 50, 51, 52, 53, 54, 55, 57, 58, 59, 60, 61, 62, 63, 64, 67, 96, 98, 99, 100, 101, 102, 103, 104, 105, 107, 108, 109, 110, 112, 114, 133, 134, 135, 136, 137, 139, 140, 141, 142, 143, 144, 145, 146, 148, 149 | 39, 41, 49, 50, 51, 52, 53, 54, 55, 57, 58, 59, 60, 61, 62, 63, 64, 67, 96, 98, 99, 100, 101, 102, 103, 104, 105, 107, 108, 109, 110, 112, 114, 133, 134, 135, 136, 137, 139, 140, 141, 142, 143, 144, 145, 146, 148, 149 | 39, 41, 49, 50, 51, 52, 53, 54, 55, 57, 58, 59, 60, 61, 62, 63, 64, 67, 96, 98, 99, 100, 101, 102, 103, 104, 105, 107, 108, 109, 110, 112, 114, 133, 134, 135, 136, 137, 139, 140, 141, 142, 143, 144, 145, 146, 148, 149 |
| 오르트구름 Lv1 | 21, 23, 92 | 21, 23, 92 | 21, 23, 92 |
| 오르트구름 Lv2 | 21, 23, 27, 40, 59, 77, 78, 79, 81, 82, 83, 88 | 21, 23, 27, 40, 59, 77, 78, 79, 81, 82, 83, 88 | 21, 23, 27, 40, 59, 77, 78, 79, 81, 82, 83, 88 |
| 오르트구름 Lv3 | 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 25, 27, 40, 45, 46, 47, 48, 49, 50, 51, 52, 53, 55, 56, 57, 59, 68, 76, 79, 80, 88, 89, 91, 100, 108 | 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 25, 27, 40, 45, 46, 47, 48, 49, 50, 51, 52, 53, 55, 56, 57, 59, 68, 76, 79, 80, 88, 89, 91, 100, 108 | 13, 14, 15, 16, 17, 18, 19, 20, 21, 23, 25, 27, 40, 45, 46, 47, 48, 49, 50, 51, 52, 53, 55, 56, 57, 59, 68, 76, 79, 80, 88, 89, 91, 100, 108 |
| 너를 보내고 일반판 | 2, 3, 4, 18, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 41, 42, 45, 46, 48, 49, 50, 54, 56, 57, 58 | 2, 3, 4, 18, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 41, 42, 45, 46, 48, 49, 50, 54, 56, 57, 58 | 2, 3, 4, 18, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 41, 42, 45, 46, 48, 49, 50, 54, 56, 57, 58 |
| 너를 보내고 쉬운판 | 2, 3, 4, 18, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 41, 42, 45, 46, 48, 49, 50, 54, 56, 57, 58 | 2, 3, 4, 18, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 41, 42, 45, 46, 48, 49, 50, 54, 56, 57, 58 | 2, 3, 4, 18, 22, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 41, 42, 45, 46, 48, 49, 50, 54, 56, 57, 58 |

### 복구된 마디의 원인

아래는 이전 또는 이번 답변 전에 틀렸다가 답변 후 일치한 마디다. 답변만으로 일치가 된 마디는 해석 문제, 답변 전부터 회복된 마디는 판독·비교 개선으로 분류했다. 두 개선이 겹치는 마디는 마지막으로 차이를 해소한 쪽을 표시했다.

| 판본 | 복구 원인 | 인쇄 마디·그림 |
|---|---|---|
| sijak | 악보 단위 해석 | [86](../../../var/qa/round17/crops/sijak-86.png) |
| peachy | 악보 단위 해석 | [53](../../../var/qa/round17/crops/peachy-53.png), [56](../../../var/qa/round17/crops/peachy-56.png), [121](../../../var/qa/round17/crops/peachy-121.png), [124](../../../var/qa/round17/crops/peachy-124.png) |
| chukbae3 | 판독·비교 개선 | [117](../../../var/qa/round17/crops/chukbae3-117.png) |
| gomin3 | 악보 단위 해석 | [3](../../../var/qa/round17/crops/gomin3-3.png), [7](../../../var/qa/round17/crops/gomin3-7.png), [9](../../../var/qa/round17/crops/gomin3-9.png), [10](../../../var/qa/round17/crops/gomin3-10.png), [11](../../../var/qa/round17/crops/gomin3-11.png), [14](../../../var/qa/round17/crops/gomin3-14.png), [15](../../../var/qa/round17/crops/gomin3-15.png), [19](../../../var/qa/round17/crops/gomin3-19.png), [23](../../../var/qa/round17/crops/gomin3-23.png), [27](../../../var/qa/round17/crops/gomin3-27.png), [31](../../../var/qa/round17/crops/gomin3-31.png), [34](../../../var/qa/round17/crops/gomin3-34.png), [35](../../../var/qa/round17/crops/gomin3-35.png), [39](../../../var/qa/round17/crops/gomin3-39.png), [43](../../../var/qa/round17/crops/gomin3-43.png), [47](../../../var/qa/round17/crops/gomin3-47.png), [49](../../../var/qa/round17/crops/gomin3-49.png), [51](../../../var/qa/round17/crops/gomin3-51.png), [55](../../../var/qa/round17/crops/gomin3-55.png), [57](../../../var/qa/round17/crops/gomin3-57.png), [58](../../../var/qa/round17/crops/gomin3-58.png), [60](../../../var/qa/round17/crops/gomin3-60.png), [64](../../../var/qa/round17/crops/gomin3-64.png), [68](../../../var/qa/round17/crops/gomin3-68.png), [72](../../../var/qa/round17/crops/gomin3-72.png), [75](../../../var/qa/round17/crops/gomin3-75.png), [76](../../../var/qa/round17/crops/gomin3-76.png), [80](../../../var/qa/round17/crops/gomin3-80.png), [84](../../../var/qa/round17/crops/gomin3-84.png), [88](../../../var/qa/round17/crops/gomin3-88.png), [90](../../../var/qa/round17/crops/gomin3-90.png), [92](../../../var/qa/round17/crops/gomin3-92.png), [95](../../../var/qa/round17/crops/gomin3-95.png), [96](../../../var/qa/round17/crops/gomin3-96.png), [98](../../../var/qa/round17/crops/gomin3-98.png), [99](../../../var/qa/round17/crops/gomin3-99.png), [100](../../../var/qa/round17/crops/gomin3-100.png), [101](../../../var/qa/round17/crops/gomin3-101.png), [106](../../../var/qa/round17/crops/gomin3-106.png), [110](../../../var/qa/round17/crops/gomin3-110.png), [114](../../../var/qa/round17/crops/gomin3-114.png), [118](../../../var/qa/round17/crops/gomin3-118.png), [120](../../../var/qa/round17/crops/gomin3-120.png), [122](../../../var/qa/round17/crops/gomin3-122.png), [126](../../../var/qa/round17/crops/gomin3-126.png), [128](../../../var/qa/round17/crops/gomin3-128.png), [129](../../../var/qa/round17/crops/gomin3-129.png) |
| sageon2 | 악보 단위 해석 | [10](../../../var/qa/round17/crops/sageon2-10.png), [18](../../../var/qa/round17/crops/sageon2-18.png), [26](../../../var/qa/round17/crops/sageon2-26.png), [27](../../../var/qa/round17/crops/sageon2-27.png), [28](../../../var/qa/round17/crops/sageon2-28.png), [29](../../../var/qa/round17/crops/sageon2-29.png), [32](../../../var/qa/round17/crops/sageon2-32.png), [35](../../../var/qa/round17/crops/sageon2-35.png), [36](../../../var/qa/round17/crops/sageon2-36.png), [38](../../../var/qa/round17/crops/sageon2-38.png), [39](../../../var/qa/round17/crops/sageon2-39.png), [40](../../../var/qa/round17/crops/sageon2-40.png), [43](../../../var/qa/round17/crops/sageon2-43.png), [44](../../../var/qa/round17/crops/sageon2-44.png), [45](../../../var/qa/round17/crops/sageon2-45.png), [46](../../../var/qa/round17/crops/sageon2-46.png), [47](../../../var/qa/round17/crops/sageon2-47.png), [48](../../../var/qa/round17/crops/sageon2-48.png), [49](../../../var/qa/round17/crops/sageon2-49.png), [52](../../../var/qa/round17/crops/sageon2-52.png), [53](../../../var/qa/round17/crops/sageon2-53.png), [54](../../../var/qa/round17/crops/sageon2-54.png), [55](../../../var/qa/round17/crops/sageon2-55.png), [57](../../../var/qa/round17/crops/sageon2-57.png), [63](../../../var/qa/round17/crops/sageon2-63.png), [66](../../../var/qa/round17/crops/sageon2-66.png), [67](../../../var/qa/round17/crops/sageon2-67.png), [68](../../../var/qa/round17/crops/sageon2-68.png), [69](../../../var/qa/round17/crops/sageon2-69.png), [70](../../../var/qa/round17/crops/sageon2-70.png), [71](../../../var/qa/round17/crops/sageon2-71.png), [74](../../../var/qa/round17/crops/sageon2-74.png), [75](../../../var/qa/round17/crops/sageon2-75.png), [76](../../../var/qa/round17/crops/sageon2-76.png), [77](../../../var/qa/round17/crops/sageon2-77.png), [78](../../../var/qa/round17/crops/sageon2-78.png), [79](../../../var/qa/round17/crops/sageon2-79.png), [80](../../../var/qa/round17/crops/sageon2-80.png), [83](../../../var/qa/round17/crops/sageon2-83.png), [84](../../../var/qa/round17/crops/sageon2-84.png), [85](../../../var/qa/round17/crops/sageon2-85.png), [86](../../../var/qa/round17/crops/sageon2-86.png), [92](../../../var/qa/round17/crops/sageon2-92.png), [95](../../../var/qa/round17/crops/sageon2-95.png), [96](../../../var/qa/round17/crops/sageon2-96.png), [99](../../../var/qa/round17/crops/sageon2-99.png), [100](../../../var/qa/round17/crops/sageon2-100.png), [101](../../../var/qa/round17/crops/sageon2-101.png), [102](../../../var/qa/round17/crops/sageon2-102.png), [103](../../../var/qa/round17/crops/sageon2-103.png), [104](../../../var/qa/round17/crops/sageon2-104.png), [105](../../../var/qa/round17/crops/sageon2-105.png), [108](../../../var/qa/round17/crops/sageon2-108.png), [109](../../../var/qa/round17/crops/sageon2-109.png), [110](../../../var/qa/round17/crops/sageon2-110.png), [111](../../../var/qa/round17/crops/sageon2-111.png) |
| anigeunde3 | 판독·비교 개선 | [54](../../../var/qa/round17/crops/anigeunde3-54.png), [55](../../../var/qa/round17/crops/anigeunde3-55.png), [95](../../../var/qa/round17/crops/anigeunde3-95.png), [96](../../../var/qa/round17/crops/anigeunde3-96.png), [118](../../../var/qa/round17/crops/anigeunde3-118.png), [119](../../../var/qa/round17/crops/anigeunde3-119.png), [120](../../../var/qa/round17/crops/anigeunde3-120.png), [127](../../../var/qa/round17/crops/anigeunde3-127.png), [128](../../../var/qa/round17/crops/anigeunde3-128.png) |
| anigeunde3 | 악보 단위 해석 | [33](../../../var/qa/round17/crops/anigeunde3-33.png) |
| hibully3 | 판독·비교 개선 | [28](../../../var/qa/round17/crops/hibully3-28.png), [45](../../../var/qa/round17/crops/hibully3-45.png), [49](../../../var/qa/round17/crops/hibully3-49.png), [50](../../../var/qa/round17/crops/hibully3-50.png), [77](../../../var/qa/round17/crops/hibully3-77.png) |
| hibully3 | 악보 단위 해석 | [12](../../../var/qa/round17/crops/hibully3-12.png), [29](../../../var/qa/round17/crops/hibully3-29.png), [32](../../../var/qa/round17/crops/hibully3-32.png), [52](../../../var/qa/round17/crops/hibully3-52.png), [65](../../../var/qa/round17/crops/hibully3-65.png), [66](../../../var/qa/round17/crops/hibully3-66.png), [67](../../../var/qa/round17/crops/hibully3-67.png), [68](../../../var/qa/round17/crops/hibully3-68.png) |
| neoege2 | 악보 단위 해석 | [32](../../../var/qa/round17/crops/neoege2-32.png), [33](../../../var/qa/round17/crops/neoege2-33.png), [34](../../../var/qa/round17/crops/neoege2-34.png), [35](../../../var/qa/round17/crops/neoege2-35.png), [36](../../../var/qa/round17/crops/neoege2-36.png), [37](../../../var/qa/round17/crops/neoege2-37.png), [38](../../../var/qa/round17/crops/neoege2-38.png), [40](../../../var/qa/round17/crops/neoege2-40.png), [41](../../../var/qa/round17/crops/neoege2-41.png), [42](../../../var/qa/round17/crops/neoege2-42.png), [43](../../../var/qa/round17/crops/neoege2-43.png), [73](../../../var/qa/round17/crops/neoege2-73.png), [75](../../../var/qa/round17/crops/neoege2-75.png) |
| gaehwa-2-text | 악보 단위 해석 | [114](../../../var/qa/round17/crops/gaehwa-2-text-114.png), [115](../../../var/qa/round17/crops/gaehwa-2-text-115.png) |
| gaehwa-3-text | 악보 단위 해석 | [85](../../../var/qa/round17/crops/gaehwa-3-text-85.png), [86](../../../var/qa/round17/crops/gaehwa-3-text-86.png), [114](../../../var/qa/round17/crops/gaehwa-3-text-114.png), [115](../../../var/qa/round17/crops/gaehwa-3-text-115.png), [118](../../../var/qa/round17/crops/gaehwa-3-text-118.png) |
| hama-1-text | 악보 단위 해석 | [99](../../../var/qa/round17/crops/hama-1-text-99.png), [100](../../../var/qa/round17/crops/hama-1-text-100.png), [101](../../../var/qa/round17/crops/hama-1-text-101.png), [102](../../../var/qa/round17/crops/hama-1-text-102.png), [103](../../../var/qa/round17/crops/hama-1-text-103.png), [104](../../../var/qa/round17/crops/hama-1-text-104.png), [105](../../../var/qa/round17/crops/hama-1-text-105.png), [106](../../../var/qa/round17/crops/hama-1-text-106.png), [107](../../../var/qa/round17/crops/hama-1-text-107.png), [108](../../../var/qa/round17/crops/hama-1-text-108.png), [109](../../../var/qa/round17/crops/hama-1-text-109.png), [110](../../../var/qa/round17/crops/hama-1-text-110.png), [111](../../../var/qa/round17/crops/hama-1-text-111.png), [112](../../../var/qa/round17/crops/hama-1-text-112.png) |
| hama-2-text | 악보 단위 해석 | [99](../../../var/qa/round17/crops/hama-2-text-99.png), [100](../../../var/qa/round17/crops/hama-2-text-100.png), [101](../../../var/qa/round17/crops/hama-2-text-101.png), [102](../../../var/qa/round17/crops/hama-2-text-102.png), [103](../../../var/qa/round17/crops/hama-2-text-103.png), [104](../../../var/qa/round17/crops/hama-2-text-104.png), [105](../../../var/qa/round17/crops/hama-2-text-105.png), [107](../../../var/qa/round17/crops/hama-2-text-107.png), [108](../../../var/qa/round17/crops/hama-2-text-108.png), [109](../../../var/qa/round17/crops/hama-2-text-109.png), [110](../../../var/qa/round17/crops/hama-2-text-110.png), [111](../../../var/qa/round17/crops/hama-2-text-111.png), [112](../../../var/qa/round17/crops/hama-2-text-112.png) |

### 답변 후 남은 차이의 분류

정답 오류 의심은 직접 보이는 열·높이 또는 인쇄 머리 수의 충돌이 있는 경우다. 머리 수 대조는 붙임줄·꾸밈음·마디 반복이 없고 PDF의 모든 머리가 판독 머리와 일대일로 연결된 마디에 한정했다. 악기만 다른 사례는 해석 문제로 분류했다. 정답 이상을 입증하지 못한 나머지는 판독 오류에 포함했다. 한 마디에 여러 차이가 있으면 첫 불일치 필드를 표시한다.

| 악보 | 분류 | 첫 차이 | 마디 수 | 인쇄 마디 그림 |
|---|---|---|---|---|
| Love is a magic | 정답 오류 의심 | 위치·시작 | 1 | [94](../../../var/qa/round17/crops/love-94.png) |
| Peachy | 정답 오류 의심 | 위치·시작 | 2 | [84](../../../var/qa/round17/crops/peachy-84.png), [88](../../../var/qa/round17/crops/peachy-88.png) |
| 축배 Lv3 | 정답 오류 의심 | 위치·시작 | 2 | [105](../../../var/qa/round17/crops/chukbae3-105.png), [112](../../../var/qa/round17/crops/chukbae3-112.png) |
| 아니 근데 진짜 Lv3 | 정답 오류 의심 | 위치·시작 | 1 | [64](../../../var/qa/round17/crops/anigeunde3-64.png) |
| Hi Bully Lv3 | 정답 오류 의심 | 위치·시작 | 6 | [54](../../../var/qa/round17/crops/hibully3-54.png), [57](../../../var/qa/round17/crops/hibully3-57.png), [62](../../../var/qa/round17/crops/hibully3-62.png), [63](../../../var/qa/round17/crops/hibully3-63.png), [64](../../../var/qa/round17/crops/hibully3-64.png), [73](../../../var/qa/round17/crops/hibully3-73.png) |
| Hi Bully Lv3 | 판독 오류 | 붙임줄·표지 | 1 | [78](../../../var/qa/round17/crops/hibully3-78.png) |
| Hi Bully Lv3 | 판독 오류 | 위치·시작 | 1 | [82](../../../var/qa/round17/crops/hibully3-82.png) |
| 청록 Lv2 | 정답 오류 의심 | 타격 수 | 1 | [87](../../../var/qa/round17/crops/cheongrok-2-text-87.png) |
| 개화 Lv3 | 판독 오류 | 타격 수 | 2 | [49](../../../var/qa/round17/crops/gaehwa-3-text-49.png), [106](../../../var/qa/round17/crops/gaehwa-3-text-106.png) |
| 하마 Lv2 | 해석 문제 | 악기 | 2 | [40](../../../var/qa/round17/crops/hama-2-text-40.png), [67](../../../var/qa/round17/crops/hama-2-text-67.png) |
| 하마 Lv2 | 정답 오류 의심 | 타격 수 | 4 | [41](../../../var/qa/round17/crops/hama-2-text-41.png), [106](../../../var/qa/round17/crops/hama-2-text-106.png), [113](../../../var/qa/round17/crops/hama-2-text-113.png), [114](../../../var/qa/round17/crops/hama-2-text-114.png) |
| 하마 Lv3 | 정답 오류 의심 | 타격 수 | 8 | [39](../../../var/qa/round17/crops/hama-3-text-39.png), [41](../../../var/qa/round17/crops/hama-3-text-41.png), [96](../../../var/qa/round17/crops/hama-3-text-96.png), [100](../../../var/qa/round17/crops/hama-3-text-100.png), [102](../../../var/qa/round17/crops/hama-3-text-102.png), [104](../../../var/qa/round17/crops/hama-3-text-104.png), [108](../../../var/qa/round17/crops/hama-3-text-108.png), [114](../../../var/qa/round17/crops/hama-3-text-114.png) |
| 하마 Lv3 | 판독 오류 | 명목 시작·악기 | 33 | [49](../../../var/qa/round17/crops/hama-3-text-49.png), [50](../../../var/qa/round17/crops/hama-3-text-50.png), [51](../../../var/qa/round17/crops/hama-3-text-51.png), [52](../../../var/qa/round17/crops/hama-3-text-52.png), [53](../../../var/qa/round17/crops/hama-3-text-53.png), [54](../../../var/qa/round17/crops/hama-3-text-54.png), [55](../../../var/qa/round17/crops/hama-3-text-55.png), [57](../../../var/qa/round17/crops/hama-3-text-57.png), [58](../../../var/qa/round17/crops/hama-3-text-58.png), [59](../../../var/qa/round17/crops/hama-3-text-59.png), [60](../../../var/qa/round17/crops/hama-3-text-60.png), [61](../../../var/qa/round17/crops/hama-3-text-61.png), [62](../../../var/qa/round17/crops/hama-3-text-62.png), [64](../../../var/qa/round17/crops/hama-3-text-64.png), [99](../../../var/qa/round17/crops/hama-3-text-99.png), [101](../../../var/qa/round17/crops/hama-3-text-101.png), [103](../../../var/qa/round17/crops/hama-3-text-103.png), [105](../../../var/qa/round17/crops/hama-3-text-105.png), [107](../../../var/qa/round17/crops/hama-3-text-107.png), [109](../../../var/qa/round17/crops/hama-3-text-109.png), [110](../../../var/qa/round17/crops/hama-3-text-110.png), [133](../../../var/qa/round17/crops/hama-3-text-133.png), [134](../../../var/qa/round17/crops/hama-3-text-134.png), [135](../../../var/qa/round17/crops/hama-3-text-135.png), [136](../../../var/qa/round17/crops/hama-3-text-136.png), [137](../../../var/qa/round17/crops/hama-3-text-137.png), [139](../../../var/qa/round17/crops/hama-3-text-139.png), [140](../../../var/qa/round17/crops/hama-3-text-140.png), [141](../../../var/qa/round17/crops/hama-3-text-141.png), [142](../../../var/qa/round17/crops/hama-3-text-142.png), [143](../../../var/qa/round17/crops/hama-3-text-143.png), [144](../../../var/qa/round17/crops/hama-3-text-144.png), [146](../../../var/qa/round17/crops/hama-3-text-146.png) |
| 하마 Lv3 | 해석 문제 | 악기 | 5 | [63](../../../var/qa/round17/crops/hama-3-text-63.png), [67](../../../var/qa/round17/crops/hama-3-text-67.png), [98](../../../var/qa/round17/crops/hama-3-text-98.png), [112](../../../var/qa/round17/crops/hama-3-text-112.png), [145](../../../var/qa/round17/crops/hama-3-text-145.png) |
| 하마 Lv3 | 판독 오류 | 타격 수 | 2 | [148](../../../var/qa/round17/crops/hama-3-text-148.png), [149](../../../var/qa/round17/crops/hama-3-text-149.png) |
| 오르트구름 Lv1 | 판독 오류 | 명목 시작·악기 | 2 | [21](../../../var/qa/round17/crops/oort-1-text-21.png), [23](../../../var/qa/round17/crops/oort-1-text-23.png) |
| 오르트구름 Lv1 | 해석 문제 | 악기 | 1 | [92](../../../var/qa/round17/crops/oort-1-text-92.png) |
| 오르트구름 Lv2 | 판독 오류 | 명목 시작·악기 | 8 | [21](../../../var/qa/round17/crops/oort-2-text-21.png), [23](../../../var/qa/round17/crops/oort-2-text-23.png), [59](../../../var/qa/round17/crops/oort-2-text-59.png), [77](../../../var/qa/round17/crops/oort-2-text-77.png), [79](../../../var/qa/round17/crops/oort-2-text-79.png), [81](../../../var/qa/round17/crops/oort-2-text-81.png), [83](../../../var/qa/round17/crops/oort-2-text-83.png), [88](../../../var/qa/round17/crops/oort-2-text-88.png) |
| 오르트구름 Lv2 | 정답 오류 의심 | 타격 수 | 3 | [27](../../../var/qa/round17/crops/oort-2-text-27.png), [78](../../../var/qa/round17/crops/oort-2-text-78.png), [82](../../../var/qa/round17/crops/oort-2-text-82.png) |
| 오르트구름 Lv2 | 해석 문제 | 악기 | 1 | [40](../../../var/qa/round17/crops/oort-2-text-40.png) |
| 오르트구름 Lv3 | 정답 오류 의심 | 타격 수 | 20 | [13](../../../var/qa/round17/crops/oort-3-text-13.png), [14](../../../var/qa/round17/crops/oort-3-text-14.png), [15](../../../var/qa/round17/crops/oort-3-text-15.png), [16](../../../var/qa/round17/crops/oort-3-text-16.png), [17](../../../var/qa/round17/crops/oort-3-text-17.png), [18](../../../var/qa/round17/crops/oort-3-text-18.png), [19](../../../var/qa/round17/crops/oort-3-text-19.png), [20](../../../var/qa/round17/crops/oort-3-text-20.png), [45](../../../var/qa/round17/crops/oort-3-text-45.png), [46](../../../var/qa/round17/crops/oort-3-text-46.png), [47](../../../var/qa/round17/crops/oort-3-text-47.png), [48](../../../var/qa/round17/crops/oort-3-text-48.png), [49](../../../var/qa/round17/crops/oort-3-text-49.png), [50](../../../var/qa/round17/crops/oort-3-text-50.png), [51](../../../var/qa/round17/crops/oort-3-text-51.png), [52](../../../var/qa/round17/crops/oort-3-text-52.png), [59](../../../var/qa/round17/crops/oort-3-text-59.png), [80](../../../var/qa/round17/crops/oort-3-text-80.png), [91](../../../var/qa/round17/crops/oort-3-text-91.png), [108](../../../var/qa/round17/crops/oort-3-text-108.png) |
| 오르트구름 Lv3 | 판독 오류 | 명목 시작·악기 | 5 | [21](../../../var/qa/round17/crops/oort-3-text-21.png), [23](../../../var/qa/round17/crops/oort-3-text-23.png), [27](../../../var/qa/round17/crops/oort-3-text-27.png), [68](../../../var/qa/round17/crops/oort-3-text-68.png), [79](../../../var/qa/round17/crops/oort-3-text-79.png) |
| 오르트구름 Lv3 | 해석 문제 | 악기 | 8 | [25](../../../var/qa/round17/crops/oort-3-text-25.png), [40](../../../var/qa/round17/crops/oort-3-text-40.png), [53](../../../var/qa/round17/crops/oort-3-text-53.png), [55](../../../var/qa/round17/crops/oort-3-text-55.png), [56](../../../var/qa/round17/crops/oort-3-text-56.png), [57](../../../var/qa/round17/crops/oort-3-text-57.png), [76](../../../var/qa/round17/crops/oort-3-text-76.png), [100](../../../var/qa/round17/crops/oort-3-text-100.png) |
| 오르트구름 Lv3 | 판독 오류 | 타격 수 | 2 | [88](../../../var/qa/round17/crops/oort-3-text-88.png), [89](../../../var/qa/round17/crops/oort-3-text-89.png) |
| 너를 보내고 일반판 | 판독 오류 | 명목 시작·악기 | 3 | [2](../../../var/qa/round17/crops/neoreul-normal-text-2.png), [26](../../../var/qa/round17/crops/neoreul-normal-text-26.png), [36](../../../var/qa/round17/crops/neoreul-normal-text-36.png) |
| 너를 보내고 일반판 | 판독 오류 | 머리·성부·음가·표지 | 18 | [3](../../../var/qa/round17/crops/neoreul-normal-text-3.png), [4](../../../var/qa/round17/crops/neoreul-normal-text-4.png), [18](../../../var/qa/round17/crops/neoreul-normal-text-18.png), [22](../../../var/qa/round17/crops/neoreul-normal-text-22.png), [24](../../../var/qa/round17/crops/neoreul-normal-text-24.png), [25](../../../var/qa/round17/crops/neoreul-normal-text-25.png), [27](../../../var/qa/round17/crops/neoreul-normal-text-27.png), [28](../../../var/qa/round17/crops/neoreul-normal-text-28.png), [37](../../../var/qa/round17/crops/neoreul-normal-text-37.png), [42](../../../var/qa/round17/crops/neoreul-normal-text-42.png), [45](../../../var/qa/round17/crops/neoreul-normal-text-45.png), [46](../../../var/qa/round17/crops/neoreul-normal-text-46.png), [48](../../../var/qa/round17/crops/neoreul-normal-text-48.png), [49](../../../var/qa/round17/crops/neoreul-normal-text-49.png), [50](../../../var/qa/round17/crops/neoreul-normal-text-50.png), [54](../../../var/qa/round17/crops/neoreul-normal-text-54.png), [56](../../../var/qa/round17/crops/neoreul-normal-text-56.png), [58](../../../var/qa/round17/crops/neoreul-normal-text-58.png) |
| 너를 보내고 일반판 | 해석 문제 | 악기 | 9 | [29](../../../var/qa/round17/crops/neoreul-normal-text-29.png), [30](../../../var/qa/round17/crops/neoreul-normal-text-30.png), [31](../../../var/qa/round17/crops/neoreul-normal-text-31.png), [32](../../../var/qa/round17/crops/neoreul-normal-text-32.png), [33](../../../var/qa/round17/crops/neoreul-normal-text-33.png), [34](../../../var/qa/round17/crops/neoreul-normal-text-34.png), [35](../../../var/qa/round17/crops/neoreul-normal-text-35.png), [41](../../../var/qa/round17/crops/neoreul-normal-text-41.png), [57](../../../var/qa/round17/crops/neoreul-normal-text-57.png) |
| 너를 보내고 쉬운판 | 판독 오류 | 명목 시작·악기 | 3 | [2](../../../var/qa/round17/crops/neoreul-easy-text-2.png), [26](../../../var/qa/round17/crops/neoreul-easy-text-26.png), [36](../../../var/qa/round17/crops/neoreul-easy-text-36.png) |
| 너를 보내고 쉬운판 | 판독 오류 | 머리·성부·음가·표지 | 18 | [3](../../../var/qa/round17/crops/neoreul-easy-text-3.png), [4](../../../var/qa/round17/crops/neoreul-easy-text-4.png), [18](../../../var/qa/round17/crops/neoreul-easy-text-18.png), [22](../../../var/qa/round17/crops/neoreul-easy-text-22.png), [24](../../../var/qa/round17/crops/neoreul-easy-text-24.png), [25](../../../var/qa/round17/crops/neoreul-easy-text-25.png), [27](../../../var/qa/round17/crops/neoreul-easy-text-27.png), [28](../../../var/qa/round17/crops/neoreul-easy-text-28.png), [37](../../../var/qa/round17/crops/neoreul-easy-text-37.png), [42](../../../var/qa/round17/crops/neoreul-easy-text-42.png), [45](../../../var/qa/round17/crops/neoreul-easy-text-45.png), [46](../../../var/qa/round17/crops/neoreul-easy-text-46.png), [48](../../../var/qa/round17/crops/neoreul-easy-text-48.png), [49](../../../var/qa/round17/crops/neoreul-easy-text-49.png), [50](../../../var/qa/round17/crops/neoreul-easy-text-50.png), [54](../../../var/qa/round17/crops/neoreul-easy-text-54.png), [56](../../../var/qa/round17/crops/neoreul-easy-text-56.png), [58](../../../var/qa/round17/crops/neoreul-easy-text-58.png) |
| 너를 보내고 쉬운판 | 해석 문제 | 악기 | 9 | [29](../../../var/qa/round17/crops/neoreul-easy-text-29.png), [30](../../../var/qa/round17/crops/neoreul-easy-text-30.png), [31](../../../var/qa/round17/crops/neoreul-easy-text-31.png), [32](../../../var/qa/round17/crops/neoreul-easy-text-32.png), [33](../../../var/qa/round17/crops/neoreul-easy-text-33.png), [34](../../../var/qa/round17/crops/neoreul-easy-text-34.png), [35](../../../var/qa/round17/crops/neoreul-easy-text-35.png), [41](../../../var/qa/round17/crops/neoreul-easy-text-41.png), [57](../../../var/qa/round17/crops/neoreul-easy-text-57.png) |

### 정답 오류 의심 근거

정답 파일은 수정하지 않았다. 아래 마디는 위 표의 전체 분모와 자동 오답에 그대로 들어 있다. 머리 수 차이는 위치·악기까지 모두 맞았음을 보장하지 않는다.

| 악보 | 그림 | 원본과 정답의 차이 |
|---|---|---|
| 청록 Lv2 | [87](../../../var/qa/round17/crops/cheongrok-2-text-87.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 15개, 정답에서 14개 |
| 하마 Lv2 | [41](../../../var/qa/round17/crops/hama-2-text-41.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 5개, 정답에서 6개 |
| 하마 Lv2 | [106](../../../var/qa/round17/crops/hama-2-text-106.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 10개, 정답에서 9개 |
| 하마 Lv2 | [113](../../../var/qa/round17/crops/hama-2-text-113.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 10개, 정답에서 8개 |
| 하마 Lv2 | [114](../../../var/qa/round17/crops/hama-2-text-114.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 11개, 정답에서 10개 |
| 하마 Lv3 | [39](../../../var/qa/round17/crops/hama-3-text-39.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 3개, 정답에서 2개 |
| 하마 Lv3 | [41](../../../var/qa/round17/crops/hama-3-text-41.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 9개, 정답에서 10개 |
| 하마 Lv3 | [96](../../../var/qa/round17/crops/hama-3-text-96.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 9개, 정답에서 8개 |
| 하마 Lv3 | [100](../../../var/qa/round17/crops/hama-3-text-100.png), [104](../../../var/qa/round17/crops/hama-3-text-104.png), [108](../../../var/qa/round17/crops/hama-3-text-108.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 10개, 정답에서 11개 |
| 하마 Lv3 | [102](../../../var/qa/round17/crops/hama-3-text-102.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 10개, 정답에서 9개 |
| 하마 Lv3 | [114](../../../var/qa/round17/crops/hama-3-text-114.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 15개, 정답에서 14개 |
| 오르트구름 Lv2 | [27](../../../var/qa/round17/crops/oort-2-text-27.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 15개, 정답에서 14개 |
| 오르트구름 Lv2 | [78](../../../var/qa/round17/crops/oort-2-text-78.png), [82](../../../var/qa/round17/crops/oort-2-text-82.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 15개, 정답에서 16개 |
| 오르트구름 Lv3 | [13](../../../var/qa/round17/crops/oort-3-text-13.png), [17](../../../var/qa/round17/crops/oort-3-text-17.png), [45](../../../var/qa/round17/crops/oort-3-text-45.png), [49](../../../var/qa/round17/crops/oort-3-text-49.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 13개, 정답에서 16개 |
| 오르트구름 Lv3 | [14](../../../var/qa/round17/crops/oort-3-text-14.png), [18](../../../var/qa/round17/crops/oort-3-text-18.png), [46](../../../var/qa/round17/crops/oort-3-text-46.png), [50](../../../var/qa/round17/crops/oort-3-text-50.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 11개, 정답에서 14개 |
| 오르트구름 Lv3 | [15](../../../var/qa/round17/crops/oort-3-text-15.png), [16](../../../var/qa/round17/crops/oort-3-text-16.png), [19](../../../var/qa/round17/crops/oort-3-text-19.png), [20](../../../var/qa/round17/crops/oort-3-text-20.png), [47](../../../var/qa/round17/crops/oort-3-text-47.png), [48](../../../var/qa/round17/crops/oort-3-text-48.png), [51](../../../var/qa/round17/crops/oort-3-text-51.png), [52](../../../var/qa/round17/crops/oort-3-text-52.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 12개, 정답에서 16개 |
| 오르트구름 Lv3 | [59](../../../var/qa/round17/crops/oort-3-text-59.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 20개, 정답에서 21개 |
| 오르트구름 Lv3 | [80](../../../var/qa/round17/crops/oort-3-text-80.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 12개, 정답에서 13개 |
| 오르트구름 Lv3 | [91](../../../var/qa/round17/crops/oort-3-text-91.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 23개, 정답에서 19개 |
| 오르트구름 Lv3 | [108](../../../var/qa/round17/crops/oort-3-text-108.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 16개, 정답에서 15개 |
| Love is a magic | [94](../../../var/qa/round17/crops/love-94.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 11개, 정답에서 12개 |
| 아니 근데 진짜 Lv3 | [64](../../../var/qa/round17/crops/anigeunde3-64.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 15개, 정답에서 16개 |
| Hi Bully Lv3 | [57](../../../var/qa/round17/crops/hibully3-57.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 17개, 정답에서 16개 |
| Hi Bully Lv3 | [63](../../../var/qa/round17/crops/hibully3-63.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 16개, 정답에서 15개 |
| Hi Bully Lv3 | [73](../../../var/qa/round17/crops/hibully3-73.png) | 붙임줄·꾸밈음·마디 반복이 없는 원본에서 머리 22개, 정답에서 21개 |
| Hi Bully Lv3 | [54](../../../var/qa/round17/crops/hibully3-54.png) | 첫 열에 원 안 ×가 인쇄되어 있다. 정답은 한 단계 아래의 일반 ×다. |
| Hi Bully Lv3 | [62](../../../var/qa/round17/crops/hibully3-62.png) | 첫 열의 둥근 머리가 뒤쪽 킥보다 한 칸 높다. 정답은 둘 다 킥이다. |
| Hi Bully Lv3 | [64](../../../var/qa/round17/crops/hibully3-64.png) | 반복되는 ×가 오선 맨 윗줄에 있다. 정답은 그 위의 칸에 둔다. |
| Peachy | [84](../../../var/qa/round17/crops/peachy-84.png) | 두 번째 8분음표 열에 아래 머리만 있다. 정답은 그 열에 하이햇을 둔다. |
| Peachy | [88](../../../var/qa/round17/crops/peachy-88.png) | 84와 같은 모양으로 두 번째 열 위쪽에 ×가 없다. |
| 축배 Lv3 | [105](../../../var/qa/round17/crops/chukbae3-105.png) | 연속 두 둥근 머리가 스네어보다 한 칸 낮다. |
| 축배 Lv3 | [112](../../../var/qa/round17/crops/chukbae3-112.png) | 첫 두 동시음의 윗머리 높이가 같은데 정답은 둘째만 스네어다. |

### 집중 검토한 회귀

개화 Lv2 114·115, Lv3 85·86·114·115·118은 긴 쉼 뒤 지시를 이어가는 답으로 복구됐다. 하마 Lv2·Lv3 67의 구절 경계와 Lv3 149의 들어오는 곡선은 계속 차이가 난다. Hi Bully에서는 ROUND-16B 자동 오답 12가 답변 전 4로 줄었으나, 다른 경고가 해제된 답변 후에는 7이었다. Peachy는 높은 ×에 크래시를 선택해 6방문을 복구했고 84·88의 머리 배치 차이가 남았다.

기존 타격 격자의 기본 가져오기 경로를 고정 커밋으로 다시 실행해 각 마디를 ROUND-16B와 대조했다. [18판본 타격 격자](../../../var/qa/round17/regression-frozen.json)

## 경고율·테스트·화면

정상 마디는 각 시점에서 정답 기보가 일치하는 인쇄 마디로 집계했다. 구형은 제공 필드가 일치하는 참조 마디다. 답변 전에는 12곡 60/1,158, 18판본 185/1,935였다. 답변 후에는 각각 32/1,288과 77/1,969였다. 머리 삭제·추가·높이·열 이동 변형을 검출했다. 양쪽 괄호 완전 삭제는 검출하지 못했다. [변형 결과](../../../var/qa/round17/mutations/results.json)

Python의 자산 누락은 E-GMD WAV/MIDI와 band_synthetic_fix_a 음원이다. 첫 실행에서 제외식이 band_mix-band를 빠뜨려 시스템 FFmpeg를 호출했고 입력 음원이 없어 실패했다. 허용 라이선스 제약을 지키지 못한 실행으로 기록한다. 최종 집계는 해당 사례와 나머지 지정 2건을 제외했다. [첫 실행](../../../var/qa/round17/tests.log) · [최종 Python 테스트](../../../var/qa/round17/final.xml) · [Node 테스트](../../../var/qa/round17/node.log)

393px에서 기본 답을 저장한 뒤 악보와 약자를 대조하고, 확정 후 새로고침을 거쳐 연주 기준을 실제로 열었다. 브라우저는 자동화한 헤드리스 Chrome을 사용했다. 8850·8851 종료와 8850~8899 잔여 리스너 0개를 확인했다. GPU를 사용하지 않았다. 원본·정답·렌더링 그림·판정 JSON은 로컬에만 있다. [브라우저와 포트 종료 기록](../../../var/qa/round17/browser-final/results.json)
