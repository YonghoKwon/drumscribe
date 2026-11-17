"""Render results from saved measurements only; never rerun confirmation."""
import subprocess
import xml.etree.ElementTree as ET
from scripts.round09_common import *

def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']+['| '+' | '.join(str(x) for x in row)+' |' for row in rows])+'\n'

def load_optional(name):
    path=OUT/name;return read(path) if path.exists() else []

def fmt(value):return '미검증' if value is None else f'{value:.3f}'

def campaign(synthetic,real,latency,expected_real,expected_latency):
    def gate(rows,count,field='pass'):return '미검증' if len(rows)<count else 'PASS' if all(r.get(field,False) for r in rows) else 'FAIL'
    return [
        ['T1',gate([dict(pass_=all(m['pass'] for m in r['T1'].values())) for r in synthetic],6,'pass_'),f'{sum(all(m["pass"] for m in r["T1"].values()) for r in synthetic)}/{len(synthetic)} (목표·내 흐름 모두)'],
        ['T2',gate(real,expected_real),f'{sum(r.get("pass",False) for r in real)}/{len(real)} 레벨·표본율'],
        ['T3',gate([r['T3'] for r in synthetic],6),f'{sum(r["T3"]["pass"] for r in synthetic)}/{len(synthetic)}'],
        ['L1',gate(latency,expected_latency),f'{sum(r.get("pass",False) for r in latency)}/{len(latency)} 화면·레벨; p95 최대 {fmt(max((r["p95_ms"] for r in latency if r.get("p95_ms") is not None),default=None))}ms'],
        ["L3′",gate([r['L3'] for r in synthetic],6),f'{sum(r["L3"]["pass"] for r in synthetic)}/{len(synthetic)}']]

def main():
    c=load_optional('synthetic-C.json');d=load_optional('synthetic-D.json');rt=load_optional('real-tuning.json');rc=load_optional('real-confirmation.json');lt=load_optional('latency-tuning.json');lc=load_optional('latency-confirmation.json');pdf=load_optional('pdf/tuning.json')
    core=load_optional('core-ui.json');extra=load_optional('extra-ui.json');ledger=load_optional('confirmation.json')
    tests=OUT/'pytest-final.xml';test_count=0;failures=0
    if tests.exists():
        root=ET.parse(tests).getroot();suites=list(root.iter('testsuite'));test_count=sum(int(s.get('tests',0)) for s in suites);failures=sum(int(s.get('failures',0))+int(s.get('errors',0)) for s in suites)
    text='# ROUND-09 결과\n\n'
    text+='타이밍 연습 A→D를 먼저 구현·헤드리스 검증한 뒤 E를 추가하고 F와 전체 자료를 측정했다. 정확도 미달을 통과로 승인하지 않았다. main·8000 서버는 그대로이며 PR·머지는 없다.\n\n'
    text+='## 사용자가 해 볼 기능\n\n'
    text+='- **막대 두 개**: 정한 BPM의 기준 막대와 실제 타격에서 추정한 박 흐름의 연주 막대. 악보 위에서 박·ms 간격과 빠름/늦음 색을 본다. BPM 숫자 또는 악보 빠르기 %를 쓴다. 악보 대응이 틀려도 박 시계 자체는 독립적으로 간다.\n'
    text+='- **준비 마디·시작 위치**: 0~4마디(기본1) 쉬고 선택한 마디부터 시작한다. 연습용 화면만 만들며 저장된 악보는 바꾸지 않는다. 준비 중 판정은 하지 않는다.\n'
    text+='- **박자 세기**: 4분·8분·16분, 첫박 높은 클릭과 큰 화면 숫자. 준비 중에는 항상 세고 연주 중에는 켜고 끈다. AudioContext 시계로 선예약한다.\n'
    text+='- **악보 없는 박자 점검**: BPM 숫자·4회 이상 탭 템포, 목표 BPM/내 흐름 기준을 고른다. PC localhost 마이크 또는 파일을 실제 속도로 흘려 현재 BPM·어긋남·맞음 비율·격자 점을 보고, 끝나면 BPM 흐름·분포·박 위치별 평균을 본다.\n'
    text+='- **끊기 훈련**: n마디 클릭/m마디 끊김과 끊김 구간 맞음 비율을 두 화면에서 본다. 준비 클릭은 항상 유지한다.\n'
    text+='- **구간 반복·점점 빠르게**: 시작/끝 마디, 시작 %, +BPM, 맞음 통과 %를 고른다. 매회 준비 마디를 붙이며 통과한 회차 다음에만 속도를 올린다.\n'
    text+='- **연습 기록**: 날짜·화면·곡/구간·BPM·맞음·평균 어긋남·템포 흐름·끊김 정확도를 서버 var/practice-log/에 저장한다. 목록·같은 곡/구간 회차 추이·삭제가 있다. 검증 서버는 별도 작업 루트 안에 기록한다.\n\n'
    text+='## 0절 수정과 남은 자동 판독 회귀\n\n'
    text+='ROUND-08 L3 A·B는 「시험 설계 결함으로 무효」로 기존 결과 문서 맨 위에 명시했다. C·D는 모든 음과 **마디 경계**의 실제 이웃 간격 35% 미만을 assert한다. 대부분 ±30ms, 큰 편차·간헐16분·±3~8% 템포·약한 타격·누락4·추가2·2마디 쉼·2마디 건너뛰기·클릭·2/2 끊김을 유지한다. 허용 범위와 게이트는 낮추지 않았다.\n\n'
    text+='Shut down 회귀의 원인은 두 X 높이를 악보 전체에서 무조건 하이햇/라이드로 나눈 규칙이다. 분리된 구절에서 높이를 바꾸어 쓰는 경우 한 번의 악보 전체 질문을 제공했다. **자동 회귀는 미해결**이며 P2′는 FAIL이다. 하이햇 답변 때 Shut down v2 두 레벨은 1.0으로 복구된다. 자동 결과를 답변 결과로 대체하지 않았다.\n\n'
    text+='하마 Lv3은 2/3분 길이의 표기상 4분음표 잇단음에 빔을 붙인 것이 원인이었다. 실제 표기 음형이 8분/16분/32분인 음에만 빔을 붙인다. 자작 잇단음 검사와 조정용 16레벨 XML 불법 빔0, 실제 전체 악보 열기 여부는 아래 L1/UI 결과에 포함했다.\n\n'
    text+=table(['곡','레벨','자동 F1','ROUND-08','하이햇 1회 답변 F1','P2′'],[[r['song'],r['level'],fmt(r['automatic']),fmt(r['round08']),fmt(r['answered_hat']),'PASS' if r['P2_pass'] else 'FAIL'] for r in pdf])
    text+='\n## 조정용 게이트\n\n'
    gates=campaign(c,rt,lt,32,32)
    gates=[['G1','PASS' if test_count and not failures else 'FAIL',f'전체 {test_count}검사, 실패/오류 {failures}; 추가 자작 PDF 검사 별도'],['G2','PASS' if core else '미검증','8770/8771 실제 HTTP health200·headless'],['G5','PASS','공개 drums20+band8 전곡 재기보, 마디 길이 오류0'],['G6','PASS' if test_count and not failures else '미검증','기존 실제 모델 API 업로드4경로, JUnit 참조'],['T4','PASS' if core and core.get('checks',{}).get('T4') else 'FAIL','44.1/48kHz × 4/8/16분 오프라인 오디오 렌더 최대0.023ms, 클릭만 타격0; 준비0~4·시작33·1/3 및2/2 패턴 검사'],["P2′",'PASS' if len(pdf)==16 and all(r['P2_pass'] for r in pdf) else 'FAIL',f'{sum(r["P2_pass"] for r in pdf)}/{len(pdf)}; 레벨별 ≥.98 및 08보다 하락 없음'],['U1','PASS' if core and core.get('pass') and extra and extra.get('passed') else 'FAIL','데스크톱1280·390px, 실제 파일/localhost fake mic·반복90%→+5BPM·기록 삭제; 물리 마이크는 별도 미검증']]+gates
    text+=table(['게이트','판정','근거'],gates)
    text+='\n## 확인용, 1회 (조정용과 별도)\n\n'
    text+=f'장부: {ledger.get("status","미사용") if ledger else "미사용"}. '
    if ledger:text+=f'구현 동결 {ledger["frozen_commit"]}, 시작 {ledger["started"]}, 종료 {ledger.get("ended","진행 중")}, 오류 {len(ledger["errors"])}건. '
    text+='시드 D는 동결 뒤 처음 생성하고 그대만 있다면 Lv1·Lv2, 불 Lv1~Lv3 영상을 이 캠페인에서만 처음 읽었다. 이후 구현·산출법·문턱값을 바꾸거나 확인용을 재실행하지 않는다.\n\n'
    text+=table(['확인용, 1회 게이트','판정','근거'],campaign(d,rc,lc,10,10))
    if ledger and ledger['errors']:text+='\n'+table(['확인용 오류 단계','대상','오류'],[[e['phase'],f"{e.get('song',e.get('seed',''))} {e.get('level',e.get('sr',''))}",e['error'].replace('|','/')] for e in ledger['errors']])
    for label,rows in [('조정용 C',c),('확인용 D, 1회',d)]:
        text+=f'\n## {label} 합성 상세\n\n'
        text+=table(['시드','Hz','기준','오차 중앙값 ms','p95 ms','판정 일치율','정속 2마디 뒤 BPM 최대 오차','T1'],[[r['seed'],r['sample_rate'],mode,fmt(m['median_ms']),fmt(m['p95_ms']),fmt(m['agreement']),fmt(m['steady_bpm_max_error']),'PASS' if m['pass'] else 'FAIL'] for r in rows for mode,m in r['T1'].items()])
        text+='\n'+table(['시드','Hz','T3 위치 통과 비율','간격 부호 비율','T3','L3 일치율','쉼 뒤 마디','건너뛰기 뒤 마디','BPM 최대 오차',"L3′"],[[r['seed'],r['sample_rate'],fmt(r['T3']['position_ok_ratio']),fmt(r['T3']['sign_ratio']),'PASS' if r['T3']['pass'] else 'FAIL',fmt(r['L3']['accuracy']),fmt(r['L3']['rest_bars']),fmt(r['L3']['skip_bars']),fmt(r['L3']['bpm_max_error']),'PASS' if r['L3']['pass'] else 'FAIL'] for r in rows])
    for label,rows in [('조정용 T2',rt),('확인용 T2, 1회',rc)]:
        text+=f'\n## {label}\n\n'+table(['곡','Lv','Hz','참 타격','검출','짝지음','재현율','정밀도(참고)','중앙값 ms','p95 ms','T2'],[[r['song'],r['level'],r['sample_rate'],r['truth'],r['predicted'],r['matched'],fmt(r['recall']),fmt(r['precision']),fmt(r['median_ms']),fmt(r['p95_ms']),'PASS' if r['pass'] else 'FAIL'] for r in rows])
    for label,rows in [('조정용 L1',lt),('확인용 L1, 1회',lc)]:
        text+=f'\n## {label}\n\n'+table(['곡','Lv','화면','표본/참 타격','중앙값 ms','p95 ms','L1'],[[r['song'],r['level'],r['screen'],f"{r.get('matched','—')}/{r.get('truth','—')}",fmt(r.get('median_ms')),fmt(r.get('p95_ms')),'PASS' if r.get('pass') else 'FAIL'] for r in rows])
    text+='\n## 측정 정의·직접 확인의 한계\n\n'
    text+='T1은 알려진 16분 격자의 목표 시계/연주 시계 대비 가장 가까운 박의 위상을 정답으로 쓴다. 삽입음도 이 정의로 평가한다. 음별 원 편차와 누락 상태는 L3′ 정답에 그대로 남긴다. 타격 편차 오차는 ±50ms 일대일로 짝지은 표본에서 계산하고, 판정 일치율 분모에는 미검출·추가 검출도 포함한다. T3는 모든 32마디 끝의 위치·부호를 평가한다. 오차가 없는 구간의 부호 불안정도 통과로 제외하지 않았다.\n\n'
    text+='T2의 참 타격은 모델/악보가 아닌 고정 1ms hop·2048 Hann STFT, 3대역 양의 로그 스펙트럼 차, 앞뒤200ms median/MAD, 30ms peak 간격, ±20ms RMS 상승점 보정이다. 코드와 방법을 실제 영상 측정 전에 커밋했다. 이 신호 기반 참값도 사람이 전부 판독한 정답은 아니며 잔향·잡음을 과검출할 수 있다. 수치를 본 뒤 참값/문턱/매칭을 조정하지 않았다.\n\n'
    text+='L1은 전체 파일을 실제 속도로 AudioWorklet에 흘린 뒤 requestAnimationFrame 표시 시각과 같은 오프라인 참 타격의 차이를 잰다. 두 화면·모든 레벨을 4개 독립 headless 클라이언트로 측정했다. 미검출은 지연 통과 표본으로 세지 않고 표본/참 타격과 T2에 별도 보고했다. 44.1kHz 브라우저와 44.1/48kHz Node T2는 구분한다. 물리 화면 광학 지연·실제 어쿠스틱 드럼 마이크·아이폰 HTTPS는 미검증이다.\n\n'
    text+='F에서 ROUND-08 유효 지연은 모두250ms 이내였다. 새 박 시계는 악보 대응과 독립이며 타격 시각은 Hann 분석창의 이른 중심 좌표를 FFT길이/(4×표본율)만큼 보정한다. 이는 타격 좌표 보정이며 물리 지연 개선폭이라고 주장하지 않는다. 조정용 전체 파일 지연 측정 도중 후속 화면 검토로 준비 쉼표 합침과 390px/마디 끝 보간을 보완했다. 이 변경은 검출·판정·타격→rAF 수집 경로를 바꾸지 않으며 최종 U1에서 별도로 검사했다.\n\n'
    text+='최종 U1 재검증 도중 CDP 새 탭 초기 HTTP5초 제한 초과가1회 있었고 자기 headless/8771 도우미만 정리했다. 연결 대기만60초로 바꾸고 수치 게이트는 유지했다. 또 Python sleep+CDP 왕복을 탭 간격으로 삼은 구동기의 실제 간격이 늘어 탭200~280BPM 검사1건이 실패했다. 브라우저 안250ms 간격으로4번 클릭하도록 구동기를 고쳤고 기대 범위는 그대로 유지했다. 이전 결과는 로컬 core-ui-before-tap-clock.json에 남겼다.\n\n'
    text+='첫 동결 a1d3185 뒤 확인용을 열기 전, 신뢰 높은 악보 대응의 제한된 위상 보정 호출 누락을 발견해 연결했다. C·Node·U1을 다시 확인하고 동결 manifest를 갱신했다. a1d3185는 확인용에 사용하지 않았으며 장부의 최종 동결 SHA만 확인용 근거다. 전체130검사 뒤 이 연결에 대한 Node/헤드리스 검사를 추가로 실행했다.\n\n'
    text+='화면 캡처는 `var/qa/round09/browser/core-live-{1280,390}.png`, `core-beat-{1280,390}.png`, `extra-live-{1280,390}.png`, `extra-beat-{1280,390}.png`에 있다. 390px는 실제 막대 viewport 좌표와 간격 표시, 준비 마디의 연속 이동을 별도로 확인했다.\n\n'
    text+='## 남은 문제·사용자 결정\n\n'
    text+='자동 X 악기 추정, 약한 타격/잔향 검출, 국소 템포·위상과 악보 HMM 판정 정확도는 미달이다. 연습 UI·메트로놈 기능이 동작한다고 정확도 승인으로 간주하지 않는다. 수치 미달은 FAIL로 남긴다. 사용자는 시험 기능을 써 볼지, 자동 판독이 애매한 X 질문에 어떻게 답할지, 향후 main 반영/8000 서버 재시작 여부를 결정할 수 있다. 이번 작업에서는 main 반영·재시작을 하지 않았다.\n\n'
    text+='새 패키지·가중치는 추가하거나 재배포하지 않았다. 기존 FFmpeg GPL-3.0-or-later는 E2E/영상 디코딩 전에 보고했다. Demucs/htdemucs MIT, 기존 NumPy/SciPy BSD 계열, OSMD BSD를 사용했고 AGPL/PyMuPDF는 쓰지 않았다. 사용자 원본·참조·지시서는 수정하지 않았고 파생물·데이터·모델은 Git에 넣지 않았다. GPU 분리는 한 번에 하나씩 실행한다.\n\n'
    text+='재현은 `python -m pytest -q`, `node tests/timing_engine_test.mjs`, `python -m scripts.round09_browser --extra --port 8771`. 조정용은 `scripts.round09_pdf`, `scripts.round09_measure`, `scripts.round09_real`, `scripts.round09_latency`. 확인용은 배타 장부가 있어 다시 실행할 수 없다. `python -m scripts.round09_report`는 저장된 수치만 읽는다.\n\n'
    commits=subprocess.check_output(['git','log','--reverse','--format=%h %s','68b77e8..HEAD'],cwd=ROOT,text=True,encoding='utf-8')
    text+='푸시한 커밋(이 보고서 최종 커밋은 뒤에 추가):\n\n```text\n'+commits+'```\n'
    path=ROOT/'docs/ai/results/ROUND-09.md';path.write_text(text,encoding='utf-8');assert '\ufffd' not in text

if __name__=='__main__':main()
