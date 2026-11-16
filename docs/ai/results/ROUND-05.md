즉시 보고: ROUND-05 A→B→C→D 완료. 피차일반은 구성 동결 커밋 후 원본/미세조정/최종 비교 1회만 수행, 확인 후 재선택 없음.

# ROUND-05 결과

브랜치 `feat/round-05-real-songs`. 동결 커밋 `023c3a4a310353d060df315ff169cc029b452d96`. 기본 구성 **original**. PR·merge 없음.

## 개화 기준선과 실제 곡 확인

모든 값은 동결 정답 시계의 정확한 16분 격자, 모든 velocity 포함. 명시된 제외 위치만 양쪽에 대칭 적용했다. 기존 두 곡 8평가의 기존 항목은 변경 전후 완전 일치했다. 새 곡의 첫 박은 영상 커서 기반이며 ±0.05초 및 음향 동기 미검증 한계를 유지한다.

|곡·레벨·역할|세부 micro 원본/미세조정/최종|킥 원본/미세조정/최종|스네어 원본/미세조정/최종|햇 묶음 원본/미세조정/최종|
|---|---|---|---|---|
|shutdown Lv1 selection|0.742857 / 0.732682 / 0.765782|0.820513 / 0.835772 / 0.835772|0.943820 / 0.957265 / 0.957265|0.783420 / 0.752784 / 0.805411|
|cheongrok Lv1 selection|0.932302 / 0.842708 / 0.869344|0.972973 / 1.000000 / 1.000000|0.969072 / 0.979167 / 0.979167|0.947536 / 0.827712 / 0.868056|
|gaehwa Lv1 selection|0.288828 / 0.431641 / 0.420952|0.419795 / 0.609665 / 0.609665|0.385892 / 0.433684 / 0.433684|0.261580 / 0.365188 / 0.353896|
|gaehwa Lv2 selection|0.061208 / 0.060746 / 0.060333|0.006873 / 0.000000 / 0.000000|0.166983 / 0.187500 / 0.187500|0.064020 / 0.016181 / 0.018663|
|gaehwa Lv3 selection|0.153509 / 0.136896 / 0.137512|0.013289 / 0.003401 / 0.003401|0.460587 / 0.412238 / 0.412238|0.063796 / 0.020040 / 0.019417|
|shutdown Lv2 confirmation|0.728578 / 0.635922 / 0.664767|0.731293 / 0.746114 / 0.746114|0.965517 / 0.943820 / 0.943820|0.773639 / 0.586698 / 0.655443|
|cheongrok Lv2 confirmation|0.764728 / 0.818220 / 0.836975|0.984985 / 1.000000 / 1.000000|0.990512 / 0.984906 / 0.984906|0.875181 / 0.761905 / 0.784601|
|pichailban Lv1 confirmation|0.650935 / 0.558972 / 0.589035|0.931174 / 0.882353 / 0.882353|0.826709 / 0.760697 / 0.760697|0.598291 / 0.507891 / 0.550725|
|pichailban Lv2 confirmation|0.718630 / 0.734338 / 0.752258|0.905207 / 0.804348 / 0.804348|0.849206 / 0.828418 / 0.828418|0.638812 / 0.745308 / 0.780051|
|pichailban Lv3 confirmation|0.746089 / 0.759394 / 0.763149|0.875769 / 0.784461 / 0.784461|0.901218 / 0.880658 / 0.880658|0.752072 / 0.788571 / 0.791822|

|곡·레벨|최종 BPM오차%|마디차|첫 박 오차초|일반/필인 micro-F1|
|---|---:|---:|---:|---|
|shutdown Lv1|0.000864|0|0.002512|0.765782/N/A|
|cheongrok Lv1|0.002738|0|0.004491|0.874489/0.834646|
|gaehwa Lv1|0.001462|-86|51.746712|0.411442/0.455142|
|gaehwa Lv2|0.003693|-85|51.800712|0.019934/0.145251|
|gaehwa Lv3|0.006427|-86|51.800133|0.006568/0.310870|
|shutdown Lv2|0.000943|0|0.001572|0.664767/N/A|
|cheongrok Lv2|0.002712|1|0.003747|0.829415/0.876640|
|pichailban Lv1|-0.003301|-84|8.606841|0.584071/0.605469|
|pichailban Lv2|-0.005408|-84|8.603752|0.775729/0.706697|
|pichailban Lv3|0.000807|-84|8.606849|0.808602/0.692756|

기보 구간은 3초 이상 키트 타격이 끊길 때 나눈 최장 연주 구간만 택하는 기존 휴리스틱이다. 새 곡에서 이 구간이 잘려 개화는 134마디 중 48~49마디, 피차일반은 167마디 중 83마디가 됐다. 격자 F1은 이 기보 구간과 별도로 전체 raw를 고정 정답 시계에서 비교한다. 개화 Lv2 킥의 한 칸 밀림 잔여는 원본239/미세조정247건이므로 낮은 격자 F1을 음향 분류만의 문제로 단정할 수 없다. 영상 커서와 오디오 시계의 독립 검수가 필요하며 이번에는 정답·시계·매칭을 바꾸지 않았다.

세부 악기별(페달·탐3종 포함), 필인/일반 분할과 오류 수는 [전체 실제 지표](../../verification/round-05-real.json), 개화 기준선은 [A 기준선](../../verification/round-05-baseline.json)에 있다. 사용자 악보·오디오·전곡 이벤트는 var/real 밖에 싣지 않았다. Shut down의 기존 정답은 햇 묶음만 있고 필인 표시가 없어 햇 세부·필인 분할은 N/A(미검증)다. 결과를 본 뒤 라벨을 추가하지 않았다.

## 하이햇·크래시 오류와 조정용 선택

아래 비교는 조정용 자료만 사용했다. 오분류 연결은 같은 칸 잔여의 진단용 연관이며 음향 인과관계를 확정하지 않는다. 격자 밀림은 ±1칸 진단으로만 세고 F1 정답으로 인정하지 않는다.

|조정용 입력|정책|햇 F1/FP/FN|크래시 F1/FP/FN|오픈→클로즈/페달 혼동|전체 1칸 밀림|
|---|---|---|---|---|---|
|shutdown Lv1 stem|original-w1h1|0.7834/68/141|0.7727/10/0|N/A|5|
|shutdown Lv1 stem|finetuned-w0h0|0.7528/41/181|0.4722/38/0|N/A|1|
|shutdown Lv1 stem|finetuned-w0h1|0.7528/41/181|0.4722/38/0|N/A|1|
|shutdown Lv1 stem|finetuned-w1h1|0.8054/55/132|0.4722/38/0|N/A|1|
|shutdown Lv1 mix|original-w1h1|0.5659/112/270|0.3820/55/0|N/A|8|
|shutdown Lv1 mix|finetuned-w0h0|0.5649/50/295|0.5172/26/2|N/A|4|
|shutdown Lv1 mix|finetuned-w0h1|0.5649/50/295|0.5172/26/2|N/A|4|
|shutdown Lv1 mix|finetuned-w1h1|0.6005/66/268|0.5172/26/2|N/A|4|
|cheongrok Lv1 stem|original-w1h1|0.9475/27/39|0.9714/1/0|0/0|0|
|cheongrok Lv1 stem|finetuned-w0h0|0.8277/8/181|0.7907/9/0|0/0|0|
|cheongrok Lv1 stem|finetuned-w0h1|0.8277/8/181|0.7907/9/0|0/0|0|
|cheongrok Lv1 stem|finetuned-w1h1|0.8681/17/135|0.7907/9/0|0/0|1|
|cheongrok Lv1 mix|original-w1h1|0.8443/70/120|0.2254/109/1|0/0|1|
|cheongrok Lv1 mix|finetuned-w0h0|0.5624/50/367|0.7907/9/0|0/0|0|
|cheongrok Lv1 mix|finetuned-w0h1|0.5624/50/367|0.7907/9/0|0/0|0|
|cheongrok Lv1 mix|finetuned-w1h1|0.6283/57/318|0.7907/9/0|0/0|2|
|gaehwa Lv1 stem|original-w1h1|0.2616/284/258|0.3857/67/19|45/0|304|
|gaehwa Lv1 stem|finetuned-w0h0|0.3652/125/247|0.4746/44/18|0/0|242|
|gaehwa Lv1 stem|finetuned-w0h1|0.3652/125/247|0.4746/44/18|0/0|242|
|gaehwa Lv1 stem|finetuned-w1h1|0.3539/153/245|0.4746/44/18|1/0|243|
|gaehwa Lv1 mix|original-w1h1|0.2433/303/263|0.2544/153/17|15/1|300|
|gaehwa Lv1 mix|finetuned-w0h0|0.1343/160/317|0.3411/61/24|0/5|242|
|gaehwa Lv1 mix|finetuned-w0h1|0.1343/160/317|0.3411/61/24|0/5|242|
|gaehwa Lv1 mix|finetuned-w1h1|0.1318/213/314|0.3411/61/24|3/5|238|
|gaehwa Lv2 stem|original-w1h1|0.0640/346/385|0.0000/119/62|10/0|682|
|gaehwa Lv2 stem|finetuned-w0h0|0.0162/203/405|0.0000/96/62|0/0|669|
|gaehwa Lv2 stem|finetuned-w0h1|0.0162/203/405|0.0000/96/62|0/0|669|
|gaehwa Lv2 stem|finetuned-w1h1|0.0187/227/404|0.0000/96/62|0/0|676|
|gaehwa Lv2 mix|original-w1h1|0.0673/394/382|0.0000/196/62|7/0|652|
|gaehwa Lv2 mix|finetuned-w0h0|0.0135/178/406|0.0000/111/62|0/0|557|
|gaehwa Lv2 mix|finetuned-w0h1|0.0135/178/406|0.0000/111/62|0/0|557|
|gaehwa Lv2 mix|finetuned-w1h1|0.0279/227/401|0.0000/111/62|2/0|562|
|gaehwa Lv3 stem|original-w1h1|0.0638/285/302|0.0115/99/73|12/0|627|
|gaehwa Lv3 stem|finetuned-w0h0|0.0200/172/317|0.0000/111/74|0/0|625|
|gaehwa Lv3 stem|finetuned-w0h1|0.0200/172/317|0.0000/111/74|0/0|625|
|gaehwa Lv3 stem|finetuned-w1h1|0.0194/188/317|0.0000/111/74|0/0|633|
|gaehwa Lv3 mix|original-w1h1|0.0615/372/300|0.0079/177/73|8/0|629|
|gaehwa Lv3 mix|finetuned-w0h0|0.0200/172/317|0.0107/112/73|0/0|513|
|gaehwa Lv3 mix|finetuned-w0h1|0.0200/172/317|0.0107/112/73|0/0|513|
|gaehwa Lv3 mix|finetuned-w1h1|0.0260/209/315|0.0107/112/73|2/0|513|

하락 원인은 두 가지로 나뉜다. 조정용 Shut down Lv1/청록 Lv1에서 햇 FN은 원본 141/39→미세조정 단독 181/181로 늘었다. 약한 타격 2차를 켜면 132/135로 줄어 후처리 OFF가 누락을 키웠음을 직접 확인했다. sustain050은 라벨만 바꾸므로 햇 묶음의 누락을 복원하지 못한다. Shut down의 햇→라이드 잔여 혼동은 45→94건으로 늘었다. 크래시는 두 곡 모두 TP17을 유지했지만 FP가 10/1→38/9로 늘어 정밀도가 하락했다. 따라서 크래시 회귀를 분리 손실이나 미검출만으로 설명할 수 없다. 개화는 일부 지표가 반대로 개선되어 모든 실제 곡의 동일한 회귀라고 일반화하지 않는다.

ON/OFF 전체 조합과 다른 심벌 혼동도 [오류 원본](../../verification/round-05-diagnosis.json)에 보존했다. 실제 타격의 미검출/오검출은 FP/FN으로 보고, 악기군 내·다른 심벌 혼동은 잔여 혼동표로 분리했다. 악기별 잔여 미검출/오검출/1칸밀림도 residual_by_class에 보존했다. 분리 전후의 오류 변화가 크더라도 단독 stem 열화의 인과 증명은 아니다. 전자드럼 중심 학습 분포와 실제 심벌 음색·잔향의 차이는 원인 가설이며, 추가 학습으로 검증하지 않았다.

고정 구성: `{'rest': 'finetuned-w0h0', 'hat': 'finetuned-w1h0', 'crash': 'original-w0h0'}`. 가중치 `161ac8f3b32deb5e27f48875f5846cc327e30c9138fab6a76f1d0656e089f701`. 탐 `spectral_adaptive`; w=약한타격2차, h=sustain050. 악기군별 소유권 하나, 같은 악기·같은 onset 중복은 높은 velocity 하나, 다른 악기 동시타격은 보존한다.

선택 기준: mean of three song micro-F1 values (gaehwa levels pool TP/FP/FN within song), both E-GMD drums_only/band_mix selection basic micro >= finetuned alone - .01; ties fewer models, weak passes, lexical. 72후보, 적격 18, 선택 평균 0.612751. E-GMD 원음/밴드 각각의 미세조정 단독 선택 기준 {'drums_only': 0.8576535586610334, 'band_mix': 0.7687464224384659}. 추가 학습 없음. [전체 후보](../../verification/round-05-selection.json).

|후보|적격|실제3곡 평균|E-GMD drums/band|
|---|---|---:|---|
|rest:finetuned-w0h0\|hat:finetuned-w1h0\|crash:original-w0h0|True|0.612751|0.856272/0.775360|
|original-w1h1|False|0.613169|0.778609/0.706982|
|finetuned-w0h0|True|0.593748|0.857654/0.768746|
|rest:finetuned-w0h0\|hat:original-w1h1\|crash:original-w0h0|False|0.622246|0.811055/0.735286|
|rest:finetuned-w0h0\|hat:original-w1h1\|crash:original-w1h0|False|0.622246|0.811055/0.735286|
|rest:finetuned-w0h0\|hat:original-w1h0\|crash:original-w0h0|False|0.621651|0.811055/0.735286|
|rest:finetuned-w0h0\|hat:original-w1h0\|crash:original-w1h0|False|0.621651|0.811055/0.735286|
|rest:finetuned-w0h0\|hat:original-w1h1\|crash:finetuned-w0h0|False|0.618170|0.811055/0.735286|

## 공개 세트·처리시간·적용

|항목|원본|미세조정 단독|최종|
|---|---:|---:|---:|
|drums_only micro|0.754614|0.838113|0.839072|
|drums_only 확인용 micro|0.717293|0.805435|0.810303|
|band_mix micro|0.737640|0.814542|0.818457|
|band_mix 확인용 micro|0.774214|0.867438|0.868121|

4분 곡 처리 **89.292초** (서버 파이프라인 89.037초). 새 별도포트 2712, decode→분리→선택한 모델→박자→MusicXML 전체 실측. 피차일반을 속도검사에 재사용하지 않았다. 사용자8000 PID 25300 보존.

적용: **original**; 사전 규칙 위반 7개. 절대 게이트 통과와 적용규칙을 분리한다. 가중치/선택 파일 부재는 원본+원본 후처리로 복귀한다. `DRUMSCRIBE_TRANSCRIBER=original`로 되돌리고, `real_songs`로 이번 고정 구성을 선택한다. 사용자8000은 재시작하지 않았다.

|적용규칙 위반 항목|원본 대비 변화|조건|
|---|---:|---|
|shutdown.snare|-0.021697|no decrease >.02 with n>=30|
|shutdown.hat|-0.118196|no decrease >.02 with n>=30|
|shutdown.all_micro|-0.063811|no detail micro decrease|
|cheongrok.hat|-0.090580|no decrease >.02 with n>=30|
|pichailban.kick|-0.084880|no decrease >.02 with n>=30|
|pichailban.snare|-0.034429|no decrease >.02 with n>=30|
|pichailban.all_micro|-0.000993|no detail micro decrease|

## 게이트

R1 ±2%, R2 마디±2/첫박≤16분1칸, R3 킥·스네어≥.80/햇≥.65, R6 정답≥30인 세부 항목≥.50/필인 micro≥.50. G3/G4/G7/G8의 기존 세트·문턱·원시±50ms 매칭은 그대로다.

|게이트|판정|측정 근거|
|---|---|---|
|G1|PASS|{'full': {'tests': 77, 'failures': 0, 'errors': 0, 'skipped': 0}, 'final': {'tests': 14, 'failures': 0, 'errors': 0, 'skipped': 0}, 'selection_guard': {'tests': 6, 'failures': 0, 'errors': 0, 'skipped': 0}}|
|G2|PASS|{'port': 2712, 'health': 200}|
|G3|FAIL|micro 0.839072, 평균 0.833831|
|G4|PASS|micro 0.818457, 평균 0.826603|
|G5|PASS|{'scores': 38, 'errors': 0}|
|G6|PASS|실제모델 API drums/band/auto/auto_drums 및 raw 불변; final suite 참고|
|G7|FAIL|crash=0.446281(n46), ride=0.927757(n686), open_hat=0.735010(n238), closed_hat=0.724092(n1550), tom=0.907348(n165)|
|G8|FAIL|high_tom=0.429448(n112), mid_tom=0.434783(n39), floor_tom=0.732673(n101)|
|R1|PASS|shutdown-lv1: 0.000864 PASS; cheongrok-lv1: 0.002738 PASS; gaehwa-lv1: 0.001462 PASS; gaehwa-lv2: 0.003693 PASS; gaehwa-lv3: 0.006427 PASS; shutdown-lv2: 0.000943 PASS; cheongrok-lv2: 0.002712 PASS; pichailban-lv1: -0.003301 PASS; pichailban-lv2: -0.005408 PASS; pichailban-lv3: 0.000807 PASS|
|R2|FAIL|shutdown-lv1: 마디Δ0, 첫박0.002512s PASS; cheongrok-lv1: 마디Δ0, 첫박0.004491s PASS; gaehwa-lv1: 마디Δ-86, 첫박51.746712s FAIL; gaehwa-lv2: 마디Δ-85, 첫박51.800712s FAIL; gaehwa-lv3: 마디Δ-86, 첫박51.800133s FAIL; shutdown-lv2: 마디Δ0, 첫박0.001572s PASS; cheongrok-lv2: 마디Δ1, 첫박0.003747s PASS; pichailban-lv1: 마디Δ-84, 첫박8.606841s FAIL; pichailban-lv2: 마디Δ-84, 첫박8.603752s FAIL; pichailban-lv3: 마디Δ-84, 첫박8.606849s FAIL|
|R3|FAIL|shutdown-lv2.kick: 0.746114 FAIL; shutdown-lv2.snare: 0.943820 PASS; shutdown-lv2.hat: 0.655443 PASS; cheongrok-lv2.kick: 1.000000 PASS; cheongrok-lv2.snare: 0.984906 PASS; cheongrok-lv2.hat: 0.784601 PASS; pichailban-lv1.kick: 0.882353 PASS; pichailban-lv1.snare: 0.760697 FAIL; pichailban-lv1.hat: 0.550725 FAIL; pichailban-lv2.kick: 0.804348 PASS; pichailban-lv2.snare: 0.828418 PASS; pichailban-lv2.hat: 0.780051 PASS; pichailban-lv3.kick: 0.784461 FAIL; pichailban-lv3.snare: 0.880658 PASS; pichailban-lv3.hat: 0.791822 PASS|
|R6|FAIL|cheongrok-lv2.open_hat: 0.652632 PASS; cheongrok-lv2.crash: 0.557377 표본<30 판정제외; cheongrok-lv2.ride: 0.000000 표본<30 판정제외; cheongrok-lv2.tom: 1.000000 표본<30 판정제외; cheongrok-lv2.fill: 0.876640 PASS; pichailban-lv2.open_hat: 0.782201 PASS; pichailban-lv2.crash: 0.809524 PASS; pichailban-lv2.ride: 0.514286 PASS; pichailban-lv2.tom: 0.666667 표본<30 판정제외; pichailban-lv2.fill: 0.706697 PASS; pichailban-lv3.open_hat: 0.777518 PASS; pichailban-lv3.crash: 0.790123 PASS; pichailban-lv3.ride: 0.483333 FAIL; pichailban-lv3.tom: 0.754286 PASS; pichailban-lv3.fill: 0.692756 PASS|
|F1|PASS|ROUND-04 audit inherited; no ROUND-05 training or user material used in training|
|F2|PASS|ROUND-04 full checkpoint replay inherited; fresh final tuning inference exact; confirmation never replayed; training bit-exact resume still FAIL7/7 maxΔ.002026960|
|F3|PASS|actual original override and genuinely absent local fine-tune path reproduce original events exactly|

G1 전체 기존 기대값은 원본 호환 모드, 최종 구성은 별도 실제 E2E·전체 기보 테스트로 검사했다. F1/F2의 학습·전체 체크포인트 재현 근거는 ROUND-04에서 승계했고 이번에는 추가 학습 없이 최종 조합의 새 조정용 추론 일치를 검증했다. 피차일반 재추론은 하지 않았다. 학습 중단복원 비트일치 7/7 FAIL(maxΔ .002026960)은 해결되지 않았다. [게이트 상세](../../verification/round-05-gates.json).

## 표기 차이와 추정 가능성(구현 없음)

|곡·레벨|꾸밈음|트레몰로 원음표|악센트|고스트|헤어핀|R/L|
|---|---:|---|---:|---:|---:|---|
|gaehwa Lv1|0|{}|0|0|0|12/16|
|gaehwa Lv2|2|{}|0|0|3|0/0|
|gaehwa Lv3|2|{'1': 12}|28|0|8|0/0|
|pichailban Lv1|0|{}|0|0|0|10/12|
|pichailban Lv2|0|{}|0|0|0|3/1|
|pichailban Lv3|0|{'2': 1}|0|6|2|0/0|

라이드벨은 매핑 미지원이나 새 악보에 명시되지 않았다. 꾸밈음·플램, 롤·32분, 악센트, 괄호 고스트, 헤어핀, 손순서, 하이햇 지속 문구, 피차일반 M(뮤트/초크 추정·미확정)이 남는다. 개화만으로 얻은 가능성 수치는 다음과 같다.

|개화 레벨|악센트 일치/기보|악센트/일반 스네어 velocity 중앙값|velocity AUC|롤 onset coverage ±50ms|
|---|---|---|---|---|
|1|0/0|N/A/127.000000|N/A|N/A|
|2|0/0|N/A/127.000000|N/A|N/A|
|3|22/28|127.000000/127.000000|0.508547|{'snare': {'reference': 24, 'matched_within_50ms': 21}}|

악센트 velocity AUC 0.508547은 강한 분리력을 보이지 않았다. 아래는 세기·간격 기반 추가 가능성 측정이며 문턱값을 선택하거나 제품 규칙을 만들지 않았다.

|개화 레벨|velocity 127 포화|H.H 지속지시 구간 격자 매치/정답|매치 중 세부상태 일치|헤어핀 전후 세기 중앙값 차이|
|---|---|---|---|---|
|1|936/1263 (74.11%)|90/296|86/90|[]|
|2|943/1206 (78.19%)|5/330|5/5|[]|
|3|890/1128 (78.90%)|5/250|4/5|[0, 0, 0]|

헤어핀은 원본 그래픽을 가장 가까운 보표·음표머리 x좌표로 투영한 보조 구간이다. 독립적으로 시간 정렬한 셈여림 정답은 아니며, 중복 그래픽은 이 가능성 조사에서만 합쳐 원본 빈도와 구분했다. 3곳의 측정 가능한 구간은 세기 차이가 모두 0이었다. H.H 세부상태 일치율은 검출된 타격에 조건부이므로 극히 낮은 격자 검출 범위를 가려서는 안 된다. 꾸밈음 앵커 ±250ms의 같은 악기 출력 수는 Lv2 1/2개, Lv3 0/0개였고 Lv2 한 곳의 최소 간격은 30ms다. 실제 꾸밈음 onset이 없어 이 수를 TP나 재현율로 취급하지 않는다.

velocity는 힘의 보정값이 아니며 검출된 스네어에 조건부인 통계다. 조정용 고스트 표본은 0이며 손순서 필드는 모든 출력에 없었다. 고스트·꾸밈음·손순서/M의 추정 정확도는 미검증이고 손순서/M은 현재 event 출력만으로 고유하게 판별할 수 없다. 롤 onset 21/24는 ±50ms 원시시각 대응 수일 뿐 롤 분류 정확도나 32분 기보 구현 검증이 아니다. 이 한계와 정답 재판독·심벌 범례·영상 동기 불확실성은 그대로 남는다.

## 보호·재현·사용자 결정

- 지시문·freeze·정답 불변, 사용자자료/데이터셋/가중치/체크포인트 미커밋, 추가 학습 없음. 시스템 설정 변경 없음. GPU는 직렬, 사용자8000 유지. 결과 수치 뒤 후보 재선택 없음.
- ROUND-04 한글 진행표는 실제 ASCII 물음표 저장 상태에서 결과 문서로 복원했다. 과거 입력 인코딩 손실은 추정이며 정확한 호출 원인은 미확정. 이번 작성기는 UTF-8 소스/쓰기 및 재독출·대체문자 검사를 수행한다.
- 재현 명령: `python -m scripts.round05_workflow a`, 이어서 `b`는 조정 단계 전용. 확인은 동결커밋 후 `python -m scripts.round05_confirmation real/public`로 수행했으며 ledger가 완료된 피차일반의 중복 평가를 차단한다. 이미 확인 완료한 이 작업에서 real 명령을 다시 실행하지 않는다.
- 사용자 결정: 실패 게이트 상태의 초안 수용 여부, 다음 회차 표기/음색·훈련재현 개선 우선순위, NC/SA를 포함한 가중치 배포 권리 검토, 사용자8000 재시작 시점과 iPhone/iPad/인쇄 직접 수용검사.

## 푸시 커밋

```text
f1febf6 docs: preserve approved ROUND-05 instructions unchanged
d44fbd0 feat: add frozen-reference exclusions and selection-only ROUND-05 workflow
fdec57f feat: add reversible family composition and guarded one-time confirmation
8e39bc2 test: record real-song baselines and cymbal regressions before selection
023c3a4 feat: freeze tuning-selected real-song composition before confirmation
c37f22a test: record one-time confirmation failures and retain original default
```
최종 보고·보호 증거 커밋은 이 파일과 함께 추가 푸시한다.
