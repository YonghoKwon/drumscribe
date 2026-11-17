"""Reporting only: consumes saved evidence, never opens confirmation media."""
import subprocess,xml.etree.ElementTree as ET
from scripts.round10_common import *

def optional(name,default=None):
    path=OUT/name;return read(path) if path.exists() else default
def f(x):return '미검증' if x is None else f'{x:.3f}' if isinstance(x,float) else str(x)
def table(headers,rows):
    return '| '+' | '.join(headers)+' |\n|'+'|'.join('---' for _ in headers)+'|\n'+''.join('| '+' | '.join(f(x).replace('|','/') for x in row)+' |\n' for row in rows)+'\n'
def verdict(value):return 'PASS' if value else 'FAIL'
def gate_rows(synthetic,real,latency,n_syn,n_real,n_lat):
    rows=[]
    for mode,label in [('target','T1 목표 BPM'),('local','T1 내 흐름')]:
        passed=sum(r['T1'][mode]['pass'] for r in synthetic)
        rows.append([label,verdict(len(synthetic)==n_syn and passed==n_syn),f'{passed}/{n_syn}; 중앙값≤5ms·p95≤15ms·판정≥.97·BPM≤1 전부'])
    rows.append(['T2',verdict(len(real)==n_real and all(r['pass'] for r in real)),f'{sum(r["pass"] for r in real)}/{n_real}; 악보 참값·±50ms 일대일'])
    for key,label in [('T3','T3 연주 막대'),('L3','L3′ 음표 판정')]:
        rows.append([label,verdict(len(synthetic)==n_syn and all(r[key]['pass'] for r in synthetic)),f'{sum(r[key]["pass"] for r in synthetic)}/{n_syn}'])
    rows.append(['L1',verdict(len(latency)==n_lat and all(r.get('pass',False) for r in latency)),f'{sum(r.get("pass",False) for r in latency)}/{n_lat}; p95 최대 '+f(max((r['p95_ms'] for r in latency if r.get('p95_ms') is not None),default=None))+'ms'])
    return rows

def synthetic_table(rows):
    return table(['시드','Hz','기준','중앙값 ms','p95 ms','판정 일치율','정속2마디 뒤 BPM 최대오차','T1'],
        [[r['seed'],r['sample_rate'],mode,m['median_ms'],m['p95_ms'],m['agreement'],m['steady_bpm_max_error'],verdict(m['pass'])] for r in rows for mode,m in r['T1'].items()])
def flow_table(rows):
    return table(['시드','Hz','T3 위치충족비','간격부호비','T3','L3′ 일치율','쉼 뒤 마디','건너뛰기 뒤 마디','BPM 최대오차','L3′'],
        [[r['seed'],r['sample_rate'],r['T3']['position_ok_ratio'],r['T3']['sign_ratio'],verdict(r['T3']['pass']),r['L3']['accuracy'],r['L3']['rest_bars'],r['L3']['skip_bars'],r['L3']['bpm_max_error'],verdict(r['L3']['pass'])] for r in rows])
def real_table(rows):
    return table(['곡','Lv','Hz','악보 참','검출','짝지음','재현율','중앙값 ms','p95 ms','T2','신호 참 수(참고)','신호 재현율(참고)'],
        [[r['song'],r['level'],r['sample_rate'],r['truth'],r['predicted'],r['matched'],r['recall'],r['median_ms'],r['p95_ms'],verdict(r['pass']),r['signal_reference']['truth'],r['signal_reference']['recall']] for r in rows])
def latency_table(rows):
    return table(['곡','Lv','화면','표본/신호 참','중앙값 ms','p95 ms','L1'],
        [[r['song'],r['level'],r['screen'],f'{r.get("matched",0)}/{r.get("truth",0)}',r.get('median_ms'),r.get('p95_ms'),verdict(r.get('pass',False))] for r in rows])

def main():
    synthetic=optional('synthetic-CD.json',[]);real=optional('real-tuning.json',[]);latency=optional('latency-tuning.json',[])
    held=optional('synthetic-E.json',[]);held_real=optional('real-confirmation.json',[]);held_latency=optional('latency-confirmation.json',[])
    pdf=optional('pdf/tuning.json',[]);cal=optional('calibration.json',[]);ledger=optional('confirmation.json',{})
    core=optional('core-ui.json',{});extra=optional('extra-ui.json',{});natural=optional('natural-ui.json',{});cal_ui=optional('calibration-ui.json',{})
    junit=OUT/'pytest-final.xml';cases=ET.parse(junit).findall('.//testcase') if junit.exists() else []
    failures=sum(c.find('failure') is not None or c.find('error') is not None for c in cases)
    skipped=sum(c.find('skipped') is not None for c in cases)
    names={c.get('name') for c in cases if c.find('failure') is None and c.find('error') is None and c.find('skipped') is None}
    g5='test_all_evaluation_songs_have_complete_measures' in names
    g6=sum(n.startswith('test_real_upload_to_musicxml_and_rescore_without_retranscription') for n in names)==4
    gates=[['G1',verdict(bool(cases) and not failures and not skipped),f'{len(cases)}검사, 실패/오류{failures}, 건너뜀{skipped}'],
           ['G2',verdict(bool(core.get('pass'))),'8800~8899 격리 실제 HTTP /health200·headless'],
           ['G5',verdict(g5),'동결 공개 평가 28곡 MusicXML 마디 길이 오류0 검사'],
           ['G6',verdict(g6),'실제 모델 API 업로드→MusicXML→재기보 4경로'],
           ['T4',verdict(core.get('checks',{}).get('T4',False)),'44.1/48kHz×4/8/16분, 최대 클릭 오차0.023ms·클릭만 입력 타격0'],
           ['U1',verdict(core.get('pass') and extra.get('passed') and natural.get('pass_') and cal_ui.get('pass_')),'기본·반복·기록·자연스크롤·보정 1280/390px; 물리 마이크 별도 미검증'],
           ['C1',verdict(len(cal)==4 and all(r['pass'] for r in cal)),f'알려진 지연 오차≤3ms {sum(r["known_delay_pass"] for r in cal)}/4, 보정 뒤 T1 포함 {sum(r["pass"] for r in cal)}/4'],
           ['P2′',verdict(len(pdf)==16 and all(r['P2_pass'] for r in pdf)),f'{sum(r["P2_pass"] for r in pdf)}/16; 09 대비 하락 {sum(not r["no_regression"] for r in pdf)}']]
    gates+=gate_rows(synthetic,real,latency,12,32,32)
    text='# ROUND-10 결과\n\n'
    text+='**정확도 최종 수용은 미완료다.** 목표 BPM 타격 시각과 자동 X 기본값은 개선됐지만 BPM 표시·내 흐름·연주 막대·음표 판정의 미달은 FAIL이다. 게이트·허용 범위·분모·기존 기대값은 낮추지 않았다.\n\n'
    text+='A→B→C→D→E 순서로 구현·단계 측정을 진행했다. E 후 통합 UI 검증에서 발견한 Worklet 생성~첫 렌더 사이 시계 연결 오류는 동결 전에 후속 보완했다. 새 설정은 기존 설정 시트에 넣었고 app-shell.css·탭·stage·transport 디자인은 유지했다.\n\n'
    freeze=ROOT/'docs/ai/results/ROUND-10-freeze.json'
    if freeze.exists():text+='구현 동결: `'+read(freeze)['code_commit']+'`. 확인용은 이 커밋과 파일 해시를 확인하고 실행했다.\n\n'
    text+='## 바꾼 방법과 전후\n\n'
    before=optional('synthetic-baseline-CD.json',[]);old={(r['seed'],r['sample_rate']):r for r in before}
    text+=table(['시드','Hz','목표 중앙값 전→후 ms','목표 판정 전→후','내 흐름 중앙값 전→후 ms','BPM 최대오차 전→후'],
        [[r['seed'],r['sample_rate'],f'{f(old.get((r["seed"],r["sample_rate"]),r)["T1"]["target"]["median_ms"])} → {f(r["T1"]["target"]["median_ms"])}',
          f'{f(old.get((r["seed"],r["sample_rate"]),r)["T1"]["target"]["agreement"])} → {f(r["T1"]["target"]["agreement"])}',
          f'{f(old.get((r["seed"],r["sample_rate"]),r)["T1"]["local"]["median_ms"])} → {f(r["T1"]["local"]["median_ms"])}',
          f'{f(old.get((r["seed"],r["sample_rate"]),r)["T1"]["target"]["steady_bpm_max_error"])} → {f(r["T1"]["target"]["steady_bpm_max_error"])}'] for r in synthetic])
    text+='BPM은 최근 8박의 가까운 격자 번호에 Theil–Sen 초기화·Huber 회귀를 맞춘다. 드문 16분음표가 템포 별칭을 만들지 않게 반박 뼈대를 먼저 찾고, 선택 격자 간격35% 밖의 배정은 회귀에서 제외한다. 4~16박 창과 연속성 사전값은 C·D에서 비교했다(`var/qa/round10/window-comparison.json`). 9092의 기존19.9 BPM 급변은 원형 위상 탐색의 짧은 문맥·별칭 선택과 관계가 있었고, 회귀·8박 창·격자 번호 보존으로 줄었지만 ≤1은 달성하지 못했다. 각 타격은 이전 관측의 시계로 먼저 판정한 뒤 다음 예측에 반영한다.\n\n'
    text+='타격 좌표는 Hann 창 중심 보정 뒤 이미 받은 파형의 시작점으로 정밀화한다. 실제 Worklet은 생성 시각 대신 현재 렌더 quantum 시각에 표본 번호를 묶어 초기 연결 간격으로20~32ms 앞당겨지는 오류를 제거했다. 해당 VM 검사는 첫 렌더 지연32ms에서도 기대 오차3ms를 그대로 요구한다. 합성의 매우 작은 오차는 자작 파형 조건 수치이며 실제 마이크 정확도로 주장하지 않는다.\n\n'
    text+='막대와 음표 판정은 같은 인과 박 흐름을 쓰며 악기는 킥/스네어/심벌 3묶음이다. 일반 악보 대응으로 위상을 끌지 않고 위치 손실 때만 확신 높은 악보 대응으로 복구한다. 반박 위치 모호성·급격한 템포 변화·반복 구절의 건너뛰기 복구는 남아 있다.\n\n'
    text+=table(['곡','Lv','자동 F1 전','자동 F1 후','08 기준','09 대비 하락 없음','P2′'],[[r['song'],r['level'],r['before'],r['automatic'],r['round08'],r['no_regression'],verdict(r['P2_pass'])] for r in pdf])
    text+='X 음표는 두 높이가 각각 충분히 긴 구절에서 같은 반주 리듬으로 반복되는 경우 하이햇을 자동 기본값으로 삼는다. 명시된 라이드·짧은 대조 구절·한 마디 동시 두 높이는 기존 해석을 유지하며 확인 질문은 남긴다. 곡 이름을 조건으로 쓰지 않는다.\n\n'
    text+='## 조정용 게이트\n\n'+table(['게이트','판정','근거'],gates)
    text+='## 확인용, 1회\n\n'
    text+=f'장부 상태: {ledger.get("status","미사용")}. 시작 {ledger.get("started","미검증")}, 종료 {ledger.get("ended","미검증")}. 완료 단계 {len(ledger.get("completed",[]))}, 오류 {len(ledger.get("errors",[]))}. E는 동결 뒤 최초 생성했고 아니 근데 진짜 Lv1~3 영상/PDF는 이 캠페인에서만 사용한다. 재선택·코드 변경·재측정은 하지 않는다.\n\n'
    text+=table(['확인용, 1회 게이트','판정','근거'],gate_rows(held,held_real,held_latency,6,6,6))
    if ledger.get('errors'):text+=table(['확인용, 1회 오류 단계','대상','오류'],[[r.get('phase'),r.get('level',r.get('seed','')),r['error'].splitlines()[-1]] for r in ledger['errors']])
    text+='## 조정용 합성 C·D 상세\n\n'+synthetic_table(synthetic)+flow_table(synthetic)
    text+='## 확인용, 1회 합성 E 상세\n\n'+synthetic_table(held)+flow_table(held)
    text+='## 조정용 T2\n\n'+real_table(real)
    baseline=optional('T2-baseline-score-truth.json',[]);index={(r['song'],r['level'],r['sample_rate']):r for r in baseline}
    text+='같은 새 악보 참값으로 저장된 ROUND-09 검출과 비교한다. ROUND-09 원래 신호 참값 T2는 **정답 정의 결함**이며 위 신호 수치는 참고다.\n\n'
    text+=table(['곡','Lv','Hz','같은 악보 참 재현율 전→후','중앙값 전→후 ms','p95 전→후 ms'],
        [[r['song'],r['level'],r['sample_rate'],f'{f(index[(r["song"],r["level"],r["sample_rate"])]["recall"])} → {f(r["recall"])}',f'{f(index[(r["song"],r["level"],r["sample_rate"])]["median_ms"])} → {f(r["median_ms"])}',f'{f(index[(r["song"],r["level"],r["sample_rate"])]["p95_ms"])} → {f(r["p95_ms"])}'] for r in real if (r['song'],r['level'],r['sample_rate']) in index])
    text+='## 확인용, 1회 T2\n\n'+real_table(held_real)
    text+='조정용은 기존 사람이 작성한 참조의 기록된 마디·불확실/제외 정책을 유지한다(예: Shut down Lv1은105마디 중88마디 참조, 악기 타격1074개가 동시타격648개로 묶임). 실제 전체 파일을 검출하되 사람이 작성하지 않은 마디를 새 정답으로 만들지 않는다. 하마의 마디별 BPM 지도를 유지했다. 확인용은 사람 검수가 없는 **PDF 가져오기 결과+원본 믹스의 소리 기준 시계**가 참이다. 0~30초10ms 상관 탐색 뒤 기존 ROUND-06 ±250ms 세부 상관을 적용했으며 PDF 오류·마디 별칭이 남을 수 있다. 이 수치는 사람이 확인한 완전한 정답 정확도와 같지 않다. A 수정은 T2에만 적용했고 T1/T3/L3′ 정답·분모 및 L1의 신호 참값은 그대로다.\n\n'
    text+='## 실제 속도 화면 지연\n\n조정용:\n\n'+latency_table(latency)+'확인용, 1회:\n\n'+latency_table(held_latency)
    text+='L1은 전체 파일 실제 속도44.1kHz AudioWorklet→requestAnimationFrame의 표시 시각이다. 고정 신호 참값에 ±50ms 일대일로 묶으며 미검출은 통과 지연 표본으로 세지 않는다. 조정용은8800·확인용은8807에서 각각4개 독립 headless 클라이언트로 실행하며 겹치는 구간에는 최대8개다. GPU 준비는 순차 실행했다. 광학 화면 지연·실제 방·아이폰 HTTPS는 미검증이다.\n\n'
    text+='첫 L1 실행은 실행기의 Path import 누락으로32개 모두 파일 재생 전에 실패했다. `latency-tuning-initial-errors.json`에 원 오류를 보존한 뒤 import를 고쳐 전체를 다시 실행했다. 표의 최종 측정은 후자다. Headless Chrome의 첫 오디오 렌더러가 time=0에 머무는 경우에는 실제 시계가 전진하는 것을 워밍업으로 확인한 뒤 측정한다. 가상 시계로 바꾸거나 지연 문턱을 늘리지 않았다.\n\n'
    text+='최초 d005b20 동결은 확인용을 사용하지 않았다. 실제 재생 검증의 대기 시간을 줄이려고 확인용 실행 포트8807·4클라이언트 병렬 설정만 추가 커밋한 뒤 최종 동결을 다시 기록했다. 앱·검출·판정·게이트·자료 선택은 바꾸지 않았고 최종 동결 이후 처음 확인용을 사용했다.\n\n'
    text+='확인용 시계의 자작 반복곡 사전 검사에서는 템플릿 꼬리30초를 잘라 검색하던 구현이3.25초 대신25.25초 별칭을 고르는 결함을 발견했다. 전체 템플릿과 파일 밖 에너지0을 쓰도록 고쳐 같은 자작 파형에서3.25초를 확인한 뒤 확인용 방법을 커밋했다. 사용자 확인용 결과로 위치를 맞추지 않았다.\n\n'
    text+='## 마이크 지연 보정과 사용 순서\n\n'
    text+=table(['Hz','주입 ms','자동 보정 ms','평균 어긋남 오차 ms','지연오차≤3ms','보정 뒤 T1 포함 C1'],[[r['sample_rate'],r['delay_ms'],r['calibration_ms'],r['mean_offset_error_ms'],verdict(r['known_delay_pass']),verdict(r['pass'])] for r in cal])
    text+='1. PC localhost에서 박자 점검 또는 연주 점검의 설정 버튼을 열고 지연 보정에서 실제 마이크를 고른다.\n2. 스피커 소리가 마이크에 들리게 한 뒤 자동 보정을 누르고 클릭8번 동안 조용히 기다린다. 저장된 ms와 흔들림을 확인한다.\n3. 스피커 대신 헤드폰을 쓰는 환경에서는 수동 보정을 누르고 준비2박 뒤 클릭에 맞춰 드럼/손뼉8번을 친다. 수동 평균에는 본인의 선행·지연 습관도 포함된다.\n4. 선택 사항으로 소리 크기 맞추기를 누른다. 처음2초 조용히, 이어 화면 안내대로 킥·스네어·하이햇을 각각 몇 번 친다. 건너뛰면 기존 검출기를 쓴다.\n5. BPM·격자·목표/내 흐름 기준을 고르고 연습한다. 보정은 두 화면의 마이크 판정과 클릭 제외 시각에 적용되고 녹음 파일에는 적용하지 않는다. 기기·출력·표본율별로 이 브라우저에 저장한다. 출력 장치·볼륨·거리·방이 바뀌면 다시 보정한다.\n\n'
    text+='자동/수동·저장·취소 UI는 실제 서버와 가상25ms DelayNode 입력에서1280/390px로 검사했다. 최초 가상 MediaStream 루프는 브라우저 자체 버퍼 약20ms가 추가돼25ms 기대에 실패했고 원 결과를 보존했다. 알려진25ms 입력 어댑터를 직접 DelayNode로 바꾼 뒤 같은≤3ms 기대를 유지해 재검증했다. 실제 마이크·스피커의 물리 지연은 사용자가 직접 보정해야 하며 본 세션에서 측정하지 않았다.\n\n'
    text+='## 검증 근거·남은 우려\n\n'
    text+='`var/qa/round10/`에 합성·게이트 요약·JUnit·UI 검사, `var/real/round10/`에 사용자 자료의 파생물·전체 텔레메트리를 둔다. 캡처는 `var/qa/round10/browser/core-{live,beat}-{1280,390}.png`, `calibration-{1280,390}.png`, `natural-count-{1280,390}.png`다. 한국어 캡처와 UTF-8 문서를 확인했다.\n\n'
    text+='새 패키지·모델·가중치는 추가하지 않았다. 영상 디코딩에는 기존 FFmpeg GPL-3.0-or-later, 직렬 드럼 분리에는 기존 Demucs/htdemucs MIT를 사용했다. main 작업 폴더의 추적 파일·8000 서버·시스템 설정·참조·지시서는 건드리지 않았고 PR·머지는 하지 않았다. 사용자 자료·데이터셋·모델은 커밋하지 않는다.\n\n'
    text+='재현(조정용만): `python -m pytest -q`, `python -m scripts.round10_measure`, `python -m scripts.round10_pdf`, `python -m scripts.round10_real`, `python -m scripts.round10_ui`, `python -m scripts.round10_calibration`, `python -m scripts.round10_latency`. 확인용 실행 명령은 다시 사용하지 않는다. 보고서는 `python -m scripts.round10_report`로 저장된 수치만 읽어 재생성한다.\n\n'
    commits=subprocess.check_output(['git','log','--reverse','--format=%h %s','6e4dfa2..HEAD'],cwd=ROOT,text=True)
    text+='푸시한 커밋(보고서 생성 시점):\n\n```text\n'+commits+'```\n'
    path=ROOT/'docs/ai/results/ROUND-10.md';path.write_text(text,encoding='utf-8');assert '\ufffd' not in text
    write(OUT/'gate-summary.json',dict(tuning=gates,confirmation=gate_rows(held,held_real,held_latency,6,6,6),confirmation_status=ledger.get('status','미사용')))

if __name__=='__main__':main()
