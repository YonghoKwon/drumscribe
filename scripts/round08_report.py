"""Report only stored measurements; never rerun a confirmation engine."""
from collections import Counter
import subprocess
import re
from scripts.round08_common import *

def optional(path,default):return read(path) if Path(path).exists() else default
def number(value,digits=6):return '미검증' if value is None else f'{value:.{digits}f}'
def recovery(value):return '관찰 구간에서 복귀 못함' if value is None else number(value)
def status(value):return '미검증' if value is None else 'PASS' if value else 'FAIL'
def all_gate(rows,key):return bool(rows) and all(r.get(key) is True for r in rows)
def complete(rows,key,expected):
    if any(r.get(key) is False for r in rows):return False
    if len(rows)!=expected or any(r.get(key) is None for r in rows):return None
    return True
def table(headers,rows):
    return '| '+' | '.join(headers)+' |\n|'+'|'.join('---' for _ in headers)+'|\n'+''.join('| '+' | '.join(str(x).replace('|','/') for x in row)+' |\n' for row in rows)+'\n'

def main():
    pdf=optional(OUT/'pdf/tuning.json',[]);robust=optional(OUT/'pdf/robustness.json',[])
    live=optional(OUT/'live/tuning.json',[]);ui=optional(OUT/'browser/tuning.json',[])
    a=optional(OUT/'live/synthetic-A.json',[]);chosen=[r for r in a if r['method']=='hmm']
    methods=optional(OUT/'live/method-comparison.json',[]);checks=optional(OUT/'checks.json',{})
    confirmed_pdf=optional(OUT/'pdf/confirmation.json',[]);confirmed_live=optional(OUT/'live/confirmation.json',[])
    confirmed_ui=optional(OUT/'browser/confirmation.json',[]);b=optional(OUT/'live/synthetic-B.json',[])
    supplemental=optional(OUT/'confirmation-hama3-48-first-use.json',None)
    if supplemental and supplemental.get('status')=='finished':
        extra=supplemental['metrics']
        assert not any((r['song'],r['level'],r['sample_rate'])==(extra['song'],extra['level'],extra['sample_rate']) for r in confirmed_live)
        confirmed_live.append(extra)
    confirmed_live.sort(key=lambda r:(r['song'],r['level'],r['sample_rate']))
    tempo_audit=[]
    for row in confirmed_pdf:
        score=read(OUT/'pdf'/row['song']/f'lv{row["level"]}/import.json')
        ref=read(SOURCE/row['song']/f'lv{row["level"]}.reference.json')
        by_number={bar['number']:bar for bar in score['bars']}
        mismatches=sum(by_number.get(bar['number'],{}).get('bpm',score['bpm'])!=bar.get('bpm',ref['bpm']) for bar in ref['bars'])
        tempo_audit.append(dict(song=row['song'],level=row['level'],metadata_P1=row['P1'],tempo_mismatch_measures=mismatches,
                                P1_full=row['P1'] and mismatches==0))
    ledger=optional(OUT/'confirmation.json',None);frozen=optional(ROOT/'docs/ai/results/ROUND-08-freeze.json',{})
    causes=Counter()
    for row in robust:causes.update(row.get('causes',{}))
    classifications=[r for path in (OUT/'pdf/robustness').glob('*/classification.json') for r in read(path)]
    original_invalid=len(classifications);fixed=sum(r['fixed'] for r in classifications)
    before=sum(r.get('before_valid') or 0 for r in robust);after=sum(r.get('duration_valid') or 0 for r in robust);total=sum(r.get('measures') or 0 for r in robust)
    prior_pass=sum((r.get('before_valid') or 0)/(r.get('measures') or 1)>=.99 for r in robust)
    pass_p3=sum(r['P3'] for r in robust)
    lines=['# ROUND-08 결과\n',
           'A→B→C 순서로 수정하고 조정용을 측정했다. 정확도 게이트 미달을 승인하거나 main에 병합하지 않았다. 사용자 8000 서버와 main 작업 폴더는 변경하지 않았다.\n',
           '**보호 위반:** P3 캐시 분류 중 필터에 실패해 동결 전 하마 Lv3 148마디의 기존 ROUND-07 가져오기 음표 출력이 노출됐다. 1마디이며 전체 악보·영상·음원·새 정답은 사전에 열지 않았다. 하마 전체는 독립 확인용으로 인정하지 않는다. 원인: PowerShell 파이프가 한국어 필터 문자열을 ASCII 물음표로 바꿨다. 이후 파일로 작성한 명시적 제외와 확인용 실행 가드를 사용했다. 노출을 되돌릴 수 없으므로 독립성 훼손을 수치와 별도로 남긴다.\n',
           ('확인용 캠페인은 **확인용, 1회**로 실행했다. 동결 커밋과 PREP 완료 SHA를 확인하고 배타적으로 장부를 만들었다. 오르트구름·시드 B는 독립 확인용, 하마는 사전 노출이 있는 참고 측정이다. 이후 동결된 가져오기·실시간·확인용 평가 코드와 문턱·방법은 변경하지 않았다.\n' if ledger else '확인용은 **미실행**이다. PREP 완료 표식과 동결 조건이 충족되지 않은 상태에서는 확인용을 열거나 생성하지 않았다. 최종 대기 상태는 아래에 기록한다.\n'),
           '## 결함별 전후\n',
           table(['결함','수정 전','수정 후·한계'],[
               ['X 음표 위치','두 높이를 모두 하이햇으로 읽음; 피차일반 v1 F1 .960514/.959556/.961749','문서 전체 위치·범례·열기/닫기 증거 수집, 두 높이 구분. 피차일반 1.0에 근접. 하나의 위치는 기본 하이햇+악보 전체 질문·단일 답변·이력·복원. 두 높이만으로 판별하는 규칙의 Shut down/청록 회귀는 아래 자동 수치에서 FAIL.'],
               ['붙임줄','개화 Lv3 49마디의 연결음을 새 타격으로 셈','짧은 Bézier 곡선도 읽고 같은 악기/높이의 이어진 음과 마디 경계 연결을 새 타격에서 제외. 자작 마디 내·마디 간 검사 통과. 이음줄·복잡한 교차 성부의 일반성은 미완료.'],
               ['빔·트레몰로','기둥 중앙을 가로지르는 사선을 추가 빔으로 오인','짧은 빔의 끝 부착과 트레몰로의 중앙 가로지름을 구분. Letter Lv3 43/57→57/57, 불 Lv3 124/146→146/146마디 길이 일치. 트레몰로 연타 수 자동 확정은 하지 않음.'],
               ['작은 음표·겹점','작게 그린 정규 리듬 음표를 꾸밈음으로 처리; 점 하나만 처리','정상 크기 음표와 같은 빔/잇단음 범위의 작은 머리는 박자를 차지. 점 열을 묶어 겹점을 계산. 셋잇단 괄호·성부·쉼표 불일치는 일부 남음.'],
               ['파일명','리뷰에서 비UTF8 multipart 제목 깨짐 관찰','정상 브라우저 Unicode를 유지하고 Latin-1로 노출된 UTF-8/CP949만 복원. 실제 headless 브라우저 한글명·CP949 HTTP 업로드 통과.'],
               ['실시간 검출','3대역 합산 1스트림·45ms 억제','3대역 독립 적응 문턱·에너지 바닥 20백분위·FFT2048/hop256·20ms 안정 에너지 확인. 동시 킥/심벌 및 약한 140BPM 16분 자작 검사 44.1/48kHz 통과. 실제 곡 L2는 미달.'],
               ['따라가기','최근 매칭의 국소 시계와 좁은 재탐색','전체 위치와 템포의 HMM/Viterbi beam24; 누락·추가 전이와 전역 복귀 상태. 위치 상실/복귀 시점 표시. L3 미달이며 안정된 사용을 보증하지 않음.'],
               ['파일 재생 시계·지연','입력 연결 전 Worklet 시계가 멈춰 보고된 타격 시간이 파일 디코딩 대기만큼 실제 시계와 어긋남','무입력도 128샘플씩 진행. 초기 Shut down Lv1의333ms(n60)는 시계 오류로 무효 처리했다. 교정 후 유효 측정은 약91ms(n596)이며333→91을 물리적 지연 개선폭으로 비교하지 않는다. SVG는 판정 변화 때만 다시 그림. 최종 곡별 유효 수치는 아래.'],
               ['기존 설정 해시 캐시','같은 크기·같은 수정 시각의 설정 변경에서 오래된 해시 재사용; 기존 검사 1 FAIL','1MiB 이하 설정은 내용으로 매번 SHA256. 큰 체크포인트 캐시는 유지. 기대값 변경 없이 최종 전체 검사 통과.']]),
           '## 실시간 방식 비교와 선택\n',
           '조정용 시드 A=8081/8082/8083을 44.1/48kHz로, 실제 비교는 Shut down Lv1·개화 Lv1을 44.1kHz로 고정했다. 기존 국소/단일 flux, 고정 템포 온라인 DTW, 템포 가설을 함께 유지하는 HMM을 비교했다. 최종 선택은 HMM이다. 합성 일치율이 가장 높고 위치·템포를 함께 추적한다는 요구에 맞지만, 실제 L4 우월성은 입증되지 않았다. 수치가 근접하고 모두 L3 FAIL이므로 이 선택을 제품 정확성 승인으로 보지 않는다.\n']
    method_rows=[]
    for method in ('local','dtw','hmm'):
        aa=[r for r in a if r['method']==method];rr=[r for r in methods if r['method']==method]
        method_rows.append([method,number(sum(r['accuracy'] for r in aa)/len(aa) if aa else None),f'{sum(r["L3_pass"] for r in aa)}/{len(aa)}',number(sum(r['L4']['ratio'] for r in rr)/len(rr) if rr else None),
                            '선택; 정확도 미달' if method=='hmm' else '비선택'])
    lines.append(table(['방법','A 일치율 평균','A L3 통과','실제 2레벨 L4 평균','선택'],method_rows))
    reasons=Counter()
    for r in live:reasons.update(r['L4'].get('causes',{}))
    lines.extend(['판정 허용 범위는 compare.py와 같은 min(40ms, 16분 길이×.18)이다. 오프라인은 미래를 포함한 마디별 국소 회귀·세부 악기 매칭을 사용하고, 실시간은 최근 32tick의 인과적 시계·거친 악기 묶음을 쓴다. 정의를 완전히 일치시키지 못했다. 시간·악기 대응 차이와 인과/오프라인 시계 차이가 남아 L4 FAIL을 그대로 기록한다.\n',
                  table(['불일치 원인(20개 표본율·레벨 합계)','건수'],sorted(reasons.items())),
                  'L2는 정답과 검출 모두 30ms 이내 동시 타격을 시간 합집합으로 묶고 기존 ±50ms 최근접 일대일 매칭을 썼다. 대역별 원 관측은 로컬에 따로 보존한다. 약한 타격을 제외하지 않았다. 원래 ROUND-07의 22.05kHz 숫자와 이번 두 표본율 수치를 같은 실험으로 간주하지 않는다. PREP 도구의 형식에서 마디별 BPM 필드를 확인해, 선언된 템포 변화는 정답 시각 좌표에 반영하는 일반 어댑터를 동결 전에 추가했다. 일정 BPM의 기존 계산은 그대로 유지하며 엔진에 정답 템포 지도를 주지 않았다.\n',
                  '## 조정용 PDF · v1/v2와 자동/질문 답변\n',
                  'P2 게이트는 자동 결과로 판단했다. 질문이 있는 악보의 답변 열은 미리 고정한 「라이드」 한 번의 답변을 문서 전체에 적용한 대안이며, 정답에 맞춰 답변을 고르지 않았다. 사용자 정답 답변을 가정해 자동 결과를 대체하지 않았다. v2가 있는 5레벨은 v2를 판정 기준으로 쓴다. v1·v2 파일은 모두 읽기 전용이다.\n'])
    rows=[]
    for r in pdf:
        refs=r['references'];v1=refs.get('v1',{});v2=refs.get('v2',{})
        rows.append([f'{r["song"]} Lv{r["level"]}',r['bpm'],r['measures'],status(r['P1']),
                     number(v1.get('round07',{}).get('P2',{}).get('f1')),number(v1.get('automatic',{}).get('P2',{}).get('f1')),
                     number(v2.get('round07',{}).get('P2',{}).get('f1')),number(v2.get('automatic',{}).get('P2',{}).get('f1')),
                     number(refs.get(r['gate_reference'],{}).get('answered_ride',{}).get('P2',{}).get('f1')) if r['questions'] else '질문 없음',
                     r['gate_reference'],status(r['P2_pass'])])
    lines.append(table(['곡·레벨','BPM','마디','P1','07/v1','08/v1 자동','07/v2','08/v2 자동','1회 답변','기준','P2'],rows))
    lines.extend(['## P3 원인 분류와 파일별 결과\n',
                  f'하마 3개·오르트구름 4개(Solo 판 포함)는 견고성에서 제외했다. 원래 스크립트의46개에 정답 없는 Shut down Lv3·청록 Lv3을 범위 감사에서 추가해 총48파일이다. 동결된 importer와 같은99% 기준을 적용했고 확인용이나 방법 선택에는 사용하지 않았다. 이전 {prior_pass}/{len(robust)}→현재 {pass_p3}/{len(robust)} 통과, 읽힌 마디 길이 일치 {before}/{total}→{after}/{total}. 기존 불일치{original_invalid}마디 중{fixed}개를 고쳤고{original_invalid-fixed}개가 남았다. 이전에 길이만 맞았던 마디{total-after-(original_invalid-fixed)}개가 새로 불일치해 최종{total-after}개다. 순개선만으로 이 회귀를 숨기지 않는다. 전체 합계가 99%를 넘더라도 **파일별 99%** 기준은 유지하므로 P3는 FAIL이다. 윤곽선 PDF 2개는 여전히 명확히 거절한다.\n',
                  table(['기존 불일치 마디의 분류','마디 수','근거/한계'],[
                      ['트레몰로/짧은 빔',causes['tremolo_or_partial_beam'],'3빔으로 읽은 마디. 대표 원본 기하를 확인했고 일반 가로지름 구분을 수정. 전 마디 독립 시각 판독은 아님.'],
                      ['잇단음/작은 정규 음표',causes['tuplet_or_small_rhythmic_head'],'기호·숫자·작은 머리·공유 빔. 괄호와 성부가 겹친 경우 미해결.'],
                      ['빔·점·성부 미해결',causes['beam_dot_or_voice_unresolved'],'나머지 길이 불일치의 잠정 분류. 여러 성부/쉼표와 변형 빔을 개별 확정하지 못함.'],
                      ['꾸밈음/겹점/반복 표시','별도 확정 집계 없음','일반 처리와 자작 검사 있음. 실패 마디 전체를 이 원인으로 확정했다고 주장하지 않음.']]),
                  table(['PDF','이전 길이 일치','현재 길이 일치','비율','P3'],[[r['pdf'],f'{r.get("before_valid","—")}/{r.get("measures","—")}',f'{r.get("duration_valid","—")}/{r.get("measures","—")}',number(r.get('ratio')),status(r['P3'])] for r in robust]),
                  '## 조정용 실제 곡 · L1/L2/L4\n'])
    ui_map={(r['song'],r['level']):r for r in ui}
    rows=[]
    for r in live:
        l1=ui_map.get((r['song'],r['level']),{}).get('L1',{})
        rows.append([f'{r["song"]} Lv{r["level"]}',r['sample_rate'],number(l1.get('p95_ms'),3) if r['sample_rate']==44100 else '화면44100',
                     number(r['L2']['recall']),number(r['L2']['precision']),status(r['L2_pass']),number(r['L4']['ratio']),r['L4']['matched_both'],status(r['L4_pass'])])
    lines.append(table(['곡·레벨','Hz','L1 p95 ms','L2 재현율','L2 정밀도','L2','L4 일치율','분모','L4'],rows))
    lines.extend(['L1은 각 전체 분리 드럼 WAV를 실제 속도로 AudioWorklet에 흘리고 SVG 갱신 다음 requestAnimationFrame 시각을 AudioContext 시계로 잰 값이다. 고정 소리 기준 시계의 타격과 ±50ms 안에 대응한 고유 타격만 지연 표본으로 썼다. 검출 실패를 지연 성공으로 감추지 않도록 L2를 별도 보고한다. 물리 화면 광학·실제 마이크·아이폰 지연은 미검증이다. 48kHz는 엔진 L2/L4 측정이며 화면은 실제 44.1kHz다.\n',
                  table(['곡·레벨','L1 표본/정답 타격','p95 ms','L1','P4','I2'],[[f'{r["song"]} Lv{r["level"]}',f'{r["L1"]["n"]}/{r["L1"]["reference_attacks"]}',number(r['L1']['p95_ms'],3),status(r['L1']['L1_pass']),status(r['P4']),status(r.get('I2'))] for r in ui]),
                  '## 조정용 합성 A · 선택 HMM\n',
                  table(['시드','Hz','일치율','쉼 뒤 마디','건너뛰기 뒤 마디','BPM 최대 오차','L3'],[[r['seed'],r['sample_rate'],number(r['accuracy']),recovery(r['restart_delay_bars']),recovery(r['skip_resync_delay_bars']),number(r['bpm_max_error']),status(r['L3_pass'])] for r in chosen]),
                  '합성은 130BPM, 마디별 ±3~8% 템포, ±20~150ms 편차, 약한 타격, 누락4·추가2, 2마디 쉼과 별도 2마디 건너뛰기, 앱 클릭을 포함한다. 정확도 .95·재동기화 ≤2마디·BPM ±2를 낮추지 않았다. 화면의 위치 상실·복귀 문구 검사는 자작 입력에서 상태를 주입해 표시만 확인했으며 실제 재동기화 성능을 통과했다고 주장하지 않는다.\n',
                  '## 게이트 · 조정용\n'])
    tuning_gates=[['G1',status(checks.get('G1')),str(checks.get('tests',{}))+'; 별도 좌표 어댑터 검사2/2'],['G2',status(optional(OUT/'browser/self.json',{}).get('health')),'격리8769 HTTP·headless·기존 API 테스트'],
                  ['G5',status(checks.get('G5')),'공개28곡 재기보 마디 길이 오류0'],['G6',status(checks.get('G6')),'기존 실제 모델 API 업로드4경로'],
                  ['P1',status(complete(pdf,'P1',10)),f'{len(pdf)}레벨 구조'],['P2',status(complete(pdf,'P2_pass',10)),f'{sum(r["P2_pass"] for r in pdf)}/{len(pdf)} ≥.98 (자동)'],
                  ['P3',status(complete(robust,'P3',48)),f'{pass_p3}/{len(robust)}파일 ≥.99'],['P4',status(complete(ui,'P4',10)),f'{len(ui)}레벨 실제 수정·복원·확정'],
                  ['L1',status(complete([r['L1'] for r in ui],'L1_pass',10)),f'{sum(r["L1"]["L1_pass"] for r in ui)}/{len(ui)}곡 p95≤250ms'],
                  ['L2',status(complete(live,'L2_pass',20)),f'{sum(r["L2_pass"] for r in live)}/{len(live)} 레벨·표본율'],
                  ['L3 A',status(complete(chosen,'L3_pass',6)),f'{sum(r["L3_pass"] for r in chosen)}/{len(chosen)}'],
                  ['L4',status(complete(live,'L4_pass',20)),f'{sum(r["L4_pass"] for r in live)}/{len(live)} ≥.85'],['I2',status(next((r.get('I2') for r in ui if (r['song'],r['level'])==('cheongrok',1)),None)),'청록 Lv1 PDF→편집→확정→전체 파일 실시간→실제 정밀 점검']]
    lines.append(table(['게이트','판정','근거'],tuning_gates))
    lines.append('## 확인용, 1회 · 조정용과 별도\n')
    if ledger:
        lines.append(f'장부 상태 {ledger["status"]}, 시작 {ledger["started"]}, 종료 {ledger.get("finished","진행")}. 처리 {len(ledger["completed"])}/6레벨, 오류 {len(ledger["errors"])}건. 하마는 아래 원시 수치와 무관하게 독립 검증 불가다.\n')
        lines.append('확인용 44.1kHz는 고정 첫박 위치에서 시작하는 실제 브라우저, 48kHz는 전체 파일을 통과시키는 Node 경로다. 같은 분리 음원이지만 입력 앞부분의 문턱 적응 이력이 달라 표본율만 바꾼 쌍대 실험으로 해석하지 않는다. 동결 평가의 P1 원시 열은 첫 BPM·박자표·펼친 마디 수만 비교했다. 하마의206→103→206→103을 발견해 저장된 가져오기 메타데이터와 정답의 마디별 BPM을 정확 일치로 추가 감사했다. 가져온 악보는 첫206만 보존하므로 **전체 BPM 일치 요구의 P1은 FAIL**로 보고한다. 엔진/가져오기 재실행·정답 수정·기준 완화는 하지 않았다.\n')
        limitations=optional(DONE,{}).get('limitations',[])
        if limitations:lines.append('PREP가 보고한 정답 판독 한계: '+' / '.join(limitations)+'\n')
        if supplemental:
            lines.append('하마 Lv3은 PDF 수정·복원·확정을 마쳤으나 전체 실시간 악보가 「Beams can only be applied to notes shorter than a quarter note」 오류로 열리지 않았다. UI/44.1kHz는 재실행하지 않았다. 원래 계획된 48kHz 스트림은 아직 실행되지 않았음을 출력 부재로 확인하고 같은 캠페인 안에서 별도 배타 장부를 만든 뒤 최초1회 수행했다. 이 결과만 합쳤으며 중복 측정은 없다. L1/44.1kHz 누락을 통과로 간주하지 않는다.\n')
        lines.append(table(['확인용, 1회','독립성','첫 BPM','마디','첫 메타 P1','P2 자동','1회 라이드 답변','P2'],[[f'{r["song"]} Lv{r["level"]}','불가: 사전 노출' if r['song']=='hama' else '독립',r['bpm'],r['measures'],status(r['P1']),number(r['P2']),number(r['references'][r['gate_reference']]['answered_ride']['P2']['f1']) if r['questions'] else '질문 없음',status(r['P2_pass'])] for r in confirmed_pdf]))
        lines.append(table(['확인용 P1 전체 BPM 감사, 저장된 결과만','첫 메타데이터','템포 불일치 마디','전체 P1'],[[f'{r["song"]} Lv{r["level"]}',status(r['metadata_P1']),r['tempo_mismatch_measures'],status(r['P1_full'])] for r in tempo_audit]))
        lines.append(table(['확인용, 1회','Hz','L2 재현율','L2 정밀도','L2','L4','L4 판정'],[[f'{r["song"]} Lv{r["level"]}',r['sample_rate'],number(r['L2']['recall']),number(r['L2']['precision']),status(r['L2_pass']),number(r['L4']['ratio']),status(r['L4_pass'])] for r in confirmed_live]))
        lines.append(table(['확인용, 1회','L1 n','p95 ms','L1','P4'],[[f'{r["song"]} Lv{r["level"]}',r['L1']['n'],number(r['L1']['p95_ms'],3),status(r['L1']['L1_pass']),status(r['P4'])] for r in confirmed_ui]))
        lines.append(table(['확인용 B, 1회','Hz','일치율','쉼 뒤 마디','건너뛰기 뒤 마디','BPM 오차','L3'],[[r['seed'],r['sample_rate'],number(r['accuracy']),recovery(r['restart_delay_bars']),recovery(r['skip_resync_delay_bars']),number(r['bpm_max_error']),status(r['L3_pass'])] for r in b]))
        lines.append(table(['확인용 게이트, 1회','판정(측정값)','범위'],[
            ['P1',status(complete(tempo_audit,'P1_full',6)),'첫 메타데이터뿐 아니라 전체 마디 BPM 일치 요구; 하마 템포 변화 누락'],
            ['P2',status(complete(confirmed_pdf,'P2_pass',6)),'자동 ≥.98'],
            ['P4',status(True if len(confirmed_pdf)==6 else None),'PDF 결과 저장은 frozen Session.exercise의 수정·정확복원·확정 성공 뒤에만 실행됨'],
            ['L1',status(complete([r['L1'] for r in confirmed_ui],'L1_pass',6)),'곡별 p95≤250ms'],
            ['L2',status(complete(confirmed_live,'L2_pass',12)),f'측정{len(confirmed_live)}/12; 하마Lv3 44.1kHz 미검증'],
            ['L3 B',status(complete(b,'L3_pass',6)),'3시드 × 44.1/48kHz'],
            ['L4',status(complete(confirmed_live,'L4_pass',12)),f'측정{len(confirmed_live)}/12, 같은 음원 정밀 점검 일치율 ≥.85']]))
        if ledger['errors']:
            lines.append(table(['확인용 오류·실패','원인','처리'],[[f'{e.get("song","")} Lv{e.get("level","")}',e['error'],'재실행 없음; 이미 계획된 미사용48kHz 단계만 별도 최초 실행' if e.get('song')=='hama' and e.get('level')==3 else '재실행 없음'] for e in ledger['errors']]))
            lines.append('실시간 악보 열기 실패는 FAIL이다. 그 때문에 수집하지 못한 지연/44.1kHz 정확도 숫자는 미검증으로 구분한다. 상세 오류와 단계는 로컬 장부에 보존했다.\n')
    else:
        wait=optional(OUT/'prep-wait.json',{})
        lines.append('PREP 대기 기록: '+str({k:v for k,v in wait.items() if k!='checks'})+f'; 확인 {len(wait.get("checks",[]))}회. P1/P2/P4/L1/L2/L3 B/L4 확인용 수치는 모두 미검증이며 실행 횟수 0이다.\n')
    lines.extend(['## 사용자가 써 볼 때 달라진 점과 남은 결정\n',
                  '- PDF 상단 질문에 한 번 답하면 악보 전체에 적용되고 이력으로 되돌릴 수 있다. 한국어 파일명과 같은 마디 PDF/악보·격자 편집 흐름을 확인했다. 기존 색·글꼴·기본 디자인은 유지했다.\n',
                  '- 실시간에서는 위치 상실과 다시 붙은 마디·시점을 표시한다. 파일 디코딩으로 시계가 밀리던 문제를 고쳤다. 실제 정확도 게이트는 미달이므로 안정적인 실시간 판정으로 수용하지 않았다.\n',
                  '- X 위치 규칙의 Shut down·청록 회귀와 기타 머리 모양의 악보별 범례 자동 판별, 반복 구간의 전역 위치 모호성, 약한 타격/잔향 오검출, 인과적 시계와 정밀 점검 정의 차이, 미해결 성부·잇단음, 윤곽선 PDF를 다음 작업으로 남긴다. 하마의 템포 변화 보존과 Lv3 전체 악보 빔 렌더 실패도 해결해야 한다. 하마를 대신할 새 독립 확인 자료도 필요하다.\n',
                  '- main 반영·사용자 8000 서버 재시작·실제 마이크와 아이폰 수용·FAIL 기능 수용 여부는 사용자 결정 사항이다. 이번 회차는 PR·머지를 만들지 않았다.\n',
                  '## 검증·라이선스·재현과 보호\n',
                  'Python conda drumscribe, Node22.15.0, 기존 pdfplumber/pdfminer(MIT), pypdf/pypdfium2/PDFium(BSD/Apache 및 제3자 고지), OSMD(BSD), Demucs/htdemucs(MIT), ADT_STR(CC BY-SA4.0)을 사용했다. FFmpeg GPL-3.0-or-later 기존 빌드는 사용 전에 즉시 보고했다. PyMuPDF/AGPL은 사용하지 않았고 새 패키지·가중치를 재배포하지 않았다.\n',
                  '재현: `python -m scripts.round08_checks`, `node tests/live_engine_test.mjs`, `node tests/round08_live_test.mjs`, `node tests/round08_worklet_test.mjs`. 실제 자료가 있어야 조정용 스크립트를 돌릴 수 있다. **확인용 명령은 장부가 이미 있으면 다시 실행할 수 없다.** 보고서 재생성 `python -m scripts.round08_report`는 저장된 측정만 읽는다.\n',
                  f'코드 동결 커밋: `{frozen.get("code_commit","아직 없음")}`. 첫 세 문서는 변경 없이 첫 커밋에 보존했다. v1 정답10개·ROUND-07 차이10개·지시서 해시를 대조한다. 사용자 자료·파생 악보/그림/음원·데이터·모델·체크포인트는 var에만 두고 Git에 추가하지 않았다. GPU 작업은 직렬로 실행하며 시작 전 사용자 큐를 확인했다. 사용자 8000의 기존 PID63008을 보존했다. 최종 보호 검증은 별도 JSON에 기록한다.\n',
                  '푸시한 커밋(최종 보고 커밋은 이후 추가):\n\n```text\n'+subprocess.check_output(['git','log','--reverse','--format=%h %s','aacc036..HEAD'],text=True,encoding='utf-8')+'```\n'])
    text='\n'.join(lines)
    if ledger and ledger['status']=='running':text='진행 중 초안: 확인용 캠페인 종료 후 최종 수치로 다시 작성합니다.\n\n'+text
    assert '\ufffd' not in text and not re.search(r'\?{2,}',text)
    path=ROOT/'docs/ai/results/ROUND-08.md';path.write_text(text,encoding='utf-8')
    verification=dict(tuning_gates=tuning_gates,pdf_tuning=pdf,pdf_robustness=robust,live_tuning=live,
                      synthetic_A=chosen,method_comparison=method_rows,browser_tuning=ui,checks=checks,
                      confirmation_used=ledger is not None,confirmation_completed=ledger.get('completed',[]) if ledger else [],confirmation_supplement=supplemental,
                      confirmation_errors=[{k:v for k,v in e.items() if k!='trace'} for e in ledger.get('errors',[])] if ledger else [],
                      confirmation_pdf=confirmed_pdf,confirmation_tempo_audit=tempo_audit,confirmation_live=confirmed_live,confirmation_browser=confirmed_ui,synthetic_B=b,
                      hama_independent=False,contamination='old ROUND-07 hama Lv3 measure148 import exposed before freeze',P3_causes=dict(causes))
    write(ROOT/'docs/verification/round-08.json',verification)
    print('report written; stored measurements only',flush=True)

if __name__=='__main__':main()
