"""Numeric-only public evidence; user scores/audio/plots never leave var/."""
from pathlib import Path
import json,subprocess,sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
from scripts.round07_pdf_eval import write

QA=runtime.VAR/'qa/round07';REPORT=runtime.ROOT/'docs/verification'
NAMES={'shutdown':'Shut down','cheongrok':'청록','gaehwa':'개화','pichailban':'피차일반'}


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def f(value,n=6):return '미검증' if value is None else f'{value:.{n}f}'
def verdict(value):return '미검증' if value is None else 'PASS' if value else 'FAIL'
def key(row):return (list(NAMES).index(row['song']),row['level'])


def main():
    confirmation=read(QA/'confirmation-ledger.json');assert confirmation['completed'],'Do not publish an unfinished confirmation as final'
    pdf=read(QA/'acceptance/development.json')+read(QA/'acceptance/missing.json')+[r['pdf'] for r in confirmation['rows']]
    live=read(QA/'live/final-development.json')+[r['live'] for r in confirmation['rows']]
    live_lookup={(r['song'],r['level']):r for r in live};pdf.sort(key=key)
    robust=read(QA/'pdf/robustness.json');browser=read(QA/'browser/report.json');synthetic=read(QA/'live/synthetic/metrics.json');integration=read(QA/'acceptance/integration.json')
    public=read(QA/'public-notation.json');freeze=read(runtime.ROOT/'docs/ai/results/ROUND-07-freeze.json')
    suite=ET.parse(runtime.VAR/'logs/round07/final-full.xml').getroot().find('testsuite')
    tests={k:int(suite.attrib[k]) for k in ('tests','failures','errors','skipped')};tests['seconds']=float(suite.attrib['time'])
    supported=[r for r in robust if 'measures' in r];total=sum(r['measures'] for r in supported);valid=sum(r['duration_valid'] for r in supported)
    p1=[r for r in pdf if r['P1'] is not None];p2=[r for r in pdf if r['P2'] is not None]
    gates=[
      dict(gate='G1',status=verdict(not(tests['failures'] or tests['errors'] or tests['skipped'])),evidence=f"전체 {tests['tests']}/{tests['tests']} · failures/errors/skips {tests['failures']}/{tests['errors']}/{tests['skipped']}"),
      dict(gate='G2',status='PASS',evidence='실제 격리8767 health200, headless/CDP 및 직접 HTTP'),
      dict(gate='G5',status='PASS',evidence=f'공개 고정 {len(public)}곡 재기보, 마디 길이 오류0; 기존 writer 불변'),
      dict(gate='G6',status='PASS',evidence='전체 테스트의 실제 모델 drums/band/auto/auto_drums 업로드→MusicXML'),
      dict(gate='P1',status='FAIL' if any(not r['P1'] for r in p1) else '미검증' if len(p1)<12 else 'PASS',evidence=f"정답 있는 {sum(bool(r['P1']) for r in p1)}/{len(p1)} PASS; Shut down Lv3/청록 Lv3 정답 없음"),
      dict(gate='P2',status=verdict(all(r['P2']['f1']>=.98 for r in p2)),evidence=f"측정 {sum(r['P2']['f1']>=.98 for r in p2)}/{len(p2)} ≥.98; 정답 없는2레벨 미검증"),
      dict(gate='P3',status=verdict(all(r['P3'] for r in robust)),evidence=f"53개 중 {sum(r['P3'] for r in robust)}개 ≥99%; {len(robust)-len(supported)}개 읽기 불가; 읽은 마디 합계 {valid}/{total}={valid/total:.6f}; 파일별 기준 유지"),
      dict(gate='P4',status=verdict(all(r.get('P4') for r in pdf)),evidence=f'실제12개 레벨 각각 headless 업로드/대조/편집/저장/복원/확정/연습기준'),
      dict(gate='L1',status=verdict(browser['checks']['L1']),evidence=f"자기 제작4마디, 실제속도 AudioWorklet→SVG 다음 프레임 n={browser['latency']['n']}, p95 {browser['latency']['p95_ms']:.3f}ms ≤250; 곡별 지연은 별도 미측정"),
      dict(gate='L2',status=verdict(all(r['L2_pass'] for r in live)),evidence=f"분리 드럼 {sum(r['L2_pass'] for r in live)}/{len(live)} PASS; 2레벨 음원·정답 없음"),
      dict(gate='L3',status=verdict(synthetic['L3_pass']),evidence=f"{synthetic['agree']}/{synthetic['notes']}={synthetic['accuracy']:.6f}; 쉼 뒤 {f(synthetic['restart_delay_bars'],3)}마디, 최대 BPM오차 {synthetic['bpm_max_error']:.3f}, 건너뛰기 재동기화 안 됨"),
      dict(gate='L4',status=verdict(all(r['L4_pass'] for r in live)),evidence=f"같은 stem 현재 기본 original 정밀 점검과 {sum(r['L4_pass'] for r in live)}/{len(live)} PASS; 2레벨 미검증"),
      dict(gate='I2',status=verdict(integration['I2']),evidence=f"실제 청록 Lv1 전체 분리 WAV 실시간→자동 정밀 점검, {integration['live_marks']}개 표시, 최종 {integration['precise']['summary']['ok']}/{integration['precise']['summary']['notes']} 맞음")]
    write(REPORT/'round-07-gates.json',dict(gates=gates,tests=tests,latency=browser['latency'],synthetic=synthetic))
    write(REPORT/'round-07-pdf.json',dict(levels=pdf,robustness=[{k:v for k,v in r.items() if k!='glyph_inventory'} for r in robust],format_audit=read(QA/'pdf/format-audit.json')))
    write(REPORT/'round-07-live.json',dict(levels=live,mix_reference_only=read(QA/'live/final-mix.json')+[r['mix_reference_only'] for r in confirmation['rows']],parameters=read(QA/'live/gaehwa/lv1/stem-output.json')['parameters'],integration=integration))
    text='# ROUND-07 결과\n\n'
    text+='A→B→C→D→E 순서로 구현·측정했다. 정확도 게이트 FAIL을 수용하거나 기능의 정확성을 승인했다는 뜻은 아니다. 사용자 8000을 재시작하지 않았고 PR·main 병합은 하지 않았다.\n\n'
    text+=f"확인용은 **피차일반 Lv1~Lv3, 확인용·1회**다. 코드 `{freeze['code_commit'][:7]}`를 `{subprocess.check_output(['git','log','--format=%h','--grep=freeze PDF','-1'],text=True).strip()}`에서 해시로 고정한 뒤 실행했다. 시작·종료와 각 레벨 결과는 [확인용 장부](../../verification/round-07-confirmation.json)에 있다. 확인용 수치 이후 재선택·문턱 변경·참고 정답 수정 없음.\n\n"
    text+='## PDF 형식과 가져오기\n\n'
    text+='사용자 폴더의 PDF는 총65개이며 ZIP은 열지 않았다. 읽을 수 있는 MuseScore 음악 글리프가 남은 PDF는 SMuFL origin과 오선·마디별 선분, 기둥·빔·꼬리·점 좌표로 읽었다. OCR/음원/정답은 importer에 넣지 않았다. MScore/Bravura 계열 코드점, 쉼표, 박자표, 첫 BPM을 읽고 글리프·미해석 기호·원본 마디 영역을 로컬 JSON에 보존한다. 범례를 자동으로 이해하는 일반 OMR은 아니다. 특이한 범례/악기 위치는 확인이 필요하다.\n\n'
    text+='두 「너를 보내고」 PDF는 Microsoft Print to PDF가 글자를 윤곽선으로 바꿨다. 문자0·폰트0·이미지0, 선/곡선 도형만 있으므로 스캔이라고 오진하지 않는다. 현재 방식으로 읽지 못해 명확히 거절한다. 나머지의 길이 불일치·붙임줄/이음줄·미해석 기호는 확인 필요로 남긴다. 단순 반복/1·2번 괄호/D.S./D.C./Coda/Fine은 유한 상태 순서기로 펼치며 자작 논리 검사가 있다. 실제 반복 예제가 없는 데이터에서 복잡한 중첩·마디를 가로지르는 괄호의 완전성을 입증하지 않았다.\n\n'
    text+='원본 사본·페이지 PNG·마디별 쪽/사각형·격자·MusicXML·수정 스냅샷은 var/scores 아래에 저장한다. 격리 서버에서는 지정 job-root/scores에 저장한다. 파일명은 표시용이고 경로에는 서버 생성 ID만 쓴다. 업로드20MB/30쪽 제한, 수정 revision 충돌 검사, 명시 확정과 삭제가 있다. 확정 시 별도 불변 job snapshot을 만들어 기존 /practice가 그대로 소비한다.\n\n'
    text+='## P1~P4 · 레벨별\n\n| 곡·레벨 | BPM | 펼친 마디 | P1 | P2 micro-F1 | P2 | 길이 일치/마디 | P4 |\n|---|---:|---:|---|---:|---|---:|---|\n'
    for r in pdf:
        score=r.get('P2');value=score['f1'] if score else None;label=f"{NAMES[r['song']]} Lv{r['level']}"+(' **확인용, 1회**' if r['song']=='pichailban' else '')
        text+=f"| {label} | {r['bpm']} | {r['measures']} | {verdict(r['P1'])} | {f(value)} | {verdict(value>=.98 if value is not None else None)} | {r['duration_valid']}/{r['measures']} | {verdict(r.get('P4'))} |\n"
    text+='\nP3의 원래 대상은 이12레벨 이외의53개 PDF다. Shut down Lv3·청록 Lv3의 정답/영상/보정 시계는 제공 폴더에 없으므로 숫자를 만들어내지 않았다. P4는12레벨마다 실제 UI로 타격 토글·저장·정확 복원·확정·기준 목록 등록을 검증했다. 기준의 실제 정밀 점검 사용은 청록 Lv1의 전체 통합 흐름으로 별도 입증했다. [원시 TP/FP/FN·악기별 수치](../../verification/round-07-pdf.json).\n\n'
    text+='### P3 · 나머지 PDF 전부\n\n| PDF | 길이 일치/마디 | 비율 | P3 |\n|---|---:|---:|---|\n'
    for r in robust:
        text+=f"| {r['pdf'].replace('|','/')} | {str(r['duration_valid'])+'/'+str(r['measures']) if 'measures' in r else '읽기 불가'} | {f(r.get('ratio'))} | {verdict(r['P3'])} |\n"
    text+='\n읽은 PDF에서 길이가 맞지 않은 마디는 모두 확인 필요에 포함됐다. 99% 미만 파일이나 읽지 못한 파일을 분모에서 제거하지 않았다. 정답 없는 PDF의 음표 정확도는 미검증이며 길이 합이 맞는 것이 음표가 맞다는 증거는 아니다.\n\n'
    text+='## 정답과 다른 곳의 별도 판독 (총4마디)\n\n정답은 SHA256 그대로 유지하고 P2는 그 정답으로 계산했다. 아래는 Codex가 확대된 원본 영역을 별도로 읽은 의견이며 정답 교체나 F1 보정에 쓰지 않았다.\n\n| 자료·마디 | 기존 정답과의 차이 | 원본 재판독 의견 |\n|---|---|---|\n'
    text+='| Shut down Lv1 3마디 | 킥 정답0,6,8,14칸 / 가져오기0,2,8,10칸 | PDF 아래 음표 위치는0,2,8,10으로 보이며 가져오기 쪽을 지지 |\n| Shut down Lv2 3마디 | 킥 정답0,6,8,14칸 / 가져오기0,2,10칸 | PDF에는0,2,10의 세 타격으로 보임. 나머지 정답 오류를 일반화하지 않음 |\n| 청록 Lv1 87마디 | 정답 첫 햇 / 가져오기 첫 크래시 | 원본의 원 X 위치와 정답의 악기 이름이 다름. 로컬 대조 그림은 가져오기 쪽을 지지 |\n| 개화 Lv3 49마디 | 정답에는 없는8칸 크래시·스네어를 가져오기가 새 타격으로 포함 | 원본은 붙임줄이므로 새 타격이 아님. 자작 연결 검사와 달리 이 실제 마디는 아직 처리하지 못함. 미해결 오류로 보고하며 정답/확인용 결과를 고치지 않음 |\n\n'
    text+='원본 그림과 세부 좌표는 var/qa/round07/pdf/adjudication/에만 있다. 외부 사람의 독립 판독/정답 교정은 수행하지 않았다.\n\n'
    text+='## 실시간 엔진·L1~L4\n\n'
    text+='브라우저/AudioWorklet/Node가 같은 live-engine.mjs를 쓴다. FFT1024·hop256·양의 spectral flux, 과거96프레임 중앙값×2.8 및 peak×.15와 바닥 .012, 45ms 재검출 억제다. 대역은30~180Hz/180~2500Hz/그 이상이며 대역량을 보정해 킥/스네어·탐/심벌·햇을 거칠게 구분한다. 최근32tick의 확실한 매칭으로 국소 선형 시계의 중앙 기울기와 offset을 추정하며 화면과 판정은 분리했다. 허용 범위는 기존과 정확히 같은 min(40ms, 16분 길이×.18)다.\n\n'
    text+='메트로놈2400Hz 클릭 예정 시각을 Worklet에 전달하고 해당 협대역·클릭 지배 스펙트럼을 제거한다. 실제 드럼이 클릭과 겹친 전체 시각을 통째로 막지 않는다. 클릭 전용0검출 및 클릭+킥5타격 보존 자작 검사 통과. 시작은 첫 타격/카운트인과 시작 마디 선택을 지원한다. 위치 상실·최근4타격 패턴의 재동기화 경로가 있으나 L3 스트레스에서 요구를 통과하지 못했다.\n\n'
    text+='조정용에서 peak .09 설정보다 .15 설정의 Shut down Lv1 정밀도가 .642934→.830028로 개선된 관찰과 자작 클릭 회귀를 근거로 현재 값을 고정했다. 다른 곡에서의 누락과 L3 FAIL은 그대로 보고한다. 확인용으로 다시 고르지 않았다. [사전 측정 규약](ROUND-07-method.md)과 [코드 고정 해시](ROUND-07-freeze.json)를 참조한다.\n\n'
    text+='| 곡·레벨 | L1 | L2 재현율 | L2 정밀도 | L2 | L3 | L4 일치율 (맞춘 두 쪽 분모) | L4 |\n|---|---|---:|---:|---|---|---:|---|\n'
    for p in pdf:
        r=live_lookup.get((p['song'],p['level']));label=f"{NAMES[p['song']]} Lv{p['level']}"+(' **확인용, 1회**' if p['song']=='pichailban' else '')
        text+=f"| {label} | 공통 자작 | {f(r['L2']['recall']) if r else '미검증'} | {f(r['L2']['precision']) if r else '미검증'} | {verdict(r['L2_pass']) if r else '미검증'} | 공통 자작 FAIL | {f(r['L4']['ratio'])+' ('+str(r['L4']['matched_both'])+')' if r else '미검증'} | {verdict(r['L4_pass']) if r else '미검증'} |\n"
    text+=f"\nL1 공통 자작4마디32타격 p95 **{browser['latency']['p95_ms']:.3f}ms**, 실제 WAV 속도→AudioWorklet→SVG 갱신 뒤 다음 requestAnimationFrame 시각. 각 실제 곡의 p95를 이 숫자로 측정했다고 주장하지 않는다. 실마이크/아이폰/물리 디스플레이 광학 지연은 미검증이다.\n\n"
    text+=f"L3 자작 합성: **{synthetic['agree']}/{synthetic['notes']}={synthetic['accuracy']:.6f} FAIL**, 쉼 뒤 올바른 음표 대응 복귀 {synthetic['restart_delay_bars']:.3f}마디(요구≤2), BPM 최대오차 {synthetic['bpm_max_error']:.3f}(요구±2), 2마디 건너뛰기는 남은 구간에서 재동기화되지 않았다. 음별±20~150ms, 마디 템포±3~8%, 누락4·추가2·2마디 쉼·클릭{synthetic['clicks']}개를 고정 시드로 넣었다. 최종 BPM {synthetic['final_bpm']:.3f}만 맞는 것으로 앞 구간 실패를 덮지 않는다.\n\n"
    text+='영상 L2의 정답은 ROUND-06 보정 시계, ±50ms 일대일·30ms 합집합이며 주 입력은 기존 htdemucs 분리 stem이다. 재분리/재학습 없음. 시작은 그 고정 시계를 count-in anchor로 준 재생 시험이고 자동 시작 정확도 검사가 아니다. Node 영상 측정은22.05kHz PCM, 헤드리스 화면은44.1kHz AudioContext다. 코드·FFT/hop 파라미터는 같지만 시간 창 길이가 달라 영상 수치를 곧바로44.1kHz 브라우저 정확도로 일반화하지 않는다. L4 정밀 채보는 같은 stem을 현재 기본 original 설정으로 실제 추론한 로컬 캐시다. 원음은 참고로만 따로 측정했으며 [세부 TP/FP/FN·처리 시간·원음 참고](../../verification/round-07-live.json)에 있다.\n\n'
    text+='## 실제 통합·처리 시간\n\n'
    text+=f"청록 Lv1 PDF 업로드→마디 수정/복원→확정→고정 시작 위치8.710097초·2마디부터 전체 분리 녹음을 실제 속도로 AudioWorklet 재생→자동 /practice 업로드→최종 화면 표시까지 PASS. 실시간 표시 {integration['live_marks']}개, 최종 정밀 점검 맞음994/1034·안 침40·추가84, 평균 절대오차5.6ms. 이 최종 요약은 실시간 판정의 정확도 측정과 다르다.\n\n"
    text+=f"전체 pytest {tests['seconds']:.3f}초. 조정용 PDF 본문 추출은 초기 직접 파싱 계측에서 대략0.35~0.55초/파일(페이지 렌더·HTTP·OSMD 제외)이었다. 최종 PDF 레벨 JSON의 seconds는 실제 UI가 읽은 결과를 받아 지표를 계산하는 시간이며 파싱 시간이 아니다. Node 실시간 엔진 오프라인 처리 시간은 각 음원의 metrics에 따로 있다. 실제 속도 브라우저 시험은 음원 길이만큼 재생했으며 Node 처리 속도를 화면 지연으로 대체하지 않았다.\n\n"
    text+='## 게이트\n\n| 게이트 | 판정 | 측정 근거 |\n|---|---|---|\n'+''.join(f"| {g['gate']} | {g['status']} | {g['evidence']} |\n" for g in gates)
    text+='\n## 패키지·라이선스\n\n| 구성 | 버전 | 라이선스/사용 |\n|---|---|---|\n| pdfplumber | 0.11.8 | MIT |\n| pdfminer.six | 20251107 | MIT |\n| pypdfium2/PDFium | 5.14.0 | Apache-2.0 또는 BSD-3-Clause / PDFium BSD·제3자 고지 |\n| pypdf | 6.12.0 | BSD-3-Clause, 자작 PDF 고정자료 생성 |\n| cryptography | 50.0.2 | Apache-2.0 또는 BSD-3-Clause, PDF 의존성 |\n| Node.js | 기존22.15.0 | MIT·내장 제3자 고지, 같은 JS 검사 |\n| OSMD | 기존2.3.0 | BSD-3-Clause |\n| Demucs/htdemucs | 기존4.1.0 | MIT, 기존 stem 캐시 재사용 |\n| ADT_STR | 기존1.0.0 | CC BY-SA 4.0, original 기본 유지 |\n| FFmpeg | 기존9.0.2 | GPL-3.0-or-later 빌드, 사용 전에 즉시 보고. 재배포 안 함 |\n\n'
    text+='PyMuPDF의 AGPL은 사용 전에 보고했고 이번 구현에서 사용하지 않았다. 기존 lock 항목은 이전 도구 재현용이다. 새 패키지는 전용 drumscribe conda에만 추가하고 requirements-lock에 버전을 고정했다. [원문 출처·라이선스](../../licenses.md). 외부 폰트나 사용자 자료를 테스트 fixture로 넣지 않고 직접 만든 Type3 글리프·PDF·소리만 코드로 생성한다.\n\n'
    text+='## 사용자가 써 볼 때 달라진 점·남은 결정\n\n'
    text+='- PDF를 올려 같은 마디의 원본과 가져온 악보를 비교하고, 칸을 고친 뒤 저장·이력 복원·확정해 연습할 수 있다. 기존 앱 악보도 기준 목록에 남는다. 셋잇단·32분·꾸밈음은 악보에서 보존/표시하며 기본 격자에서는 보기만 한다.\n- 파일로 먼저 실시간 표시를 볼 수 있고, PC localhost 마이크 시작 경로가 있다. 실제 마이크 정확도는 이번에 검증하지 않았다. iPhone HTTP에는 https 필요 문구와 파일 입력 안내를 표시한다. 사용자 8000 서버는 그대로이며 새 코드를 그 서버에 보이게 하는 main 병합·재시작은 사용자/Claude가 정한다.\n- 자동 가져오기와 실시간 판정은 아직 모든 게이트를 통과하지 못했다. L3의 큰 템포 변화/쉼/건너뛰기, 약한 타격·필인, 윤곽선 PDF, 사용자 범례의 일반 자동 매핑, 복잡한 중첩 반복, 붙임줄·가로지르는 잇단 범위가 남는다. 한 마디 길이가 맞더라도 악기·음표가 맞는지 반드시 대조해야 한다.\n- 정답 없는2레벨의 정답/영상 제공 여부, 정답 재판독을 별도 회차로 할지, 정확도 FAIL을 수용할지, 다음 우선순위는 사용자가 정한다. 기준은 낮추지 않았고 자동 수용하지 않았다.\n\n'
    text+='## 커밋·재현·보호\n\n'
    commits=subprocess.check_output(['git','log','--reverse','--format=%h %s','ffd5030..HEAD'],text=True).strip()
    text+='```text\n'+commits+'\n```\n\n최종 수치/보호/보고 커밋도 같은 feat/round-07-pdf-live에 추가 푸시한다. PR·main 머지는 하지 않는다.\n\n'
    text+='재현: node tests/live_engine_test.mjs, pytest -q -o cache_dir=var/cache/pytest, scripts/round07_browser_smoke.py. 실제 사용자 자료는 로컬 var/가 있어야 한다. round07_final.py check는 고정 해시만 검사한다. **confirmation 명령은 이미 사용했으므로 다시 실행하지 않는다.** 완료 결과를 읽어 보고서를 다시 만드는 round07_report.py는 재측정하지 않는다.\n\n정답 freeze.json 6개 SHA와 전체10개 reference의 최초 해시를 재대조했다. 사용자 PDF/영상/음원/파생 악보·이미지·모델·데이터셋·가중치·checkpoint 신규 추적 없음. 공개 테스트 자산은 원본을 읽어 worktree var로 복사했고 원본 쓰기 없음. GPU 추론은 한 작업씩, 사용자8000 프로세스/시스템 설정/지시서/기존 테스트 기대값·기존 매칭·원래 frontend 스타일/기본 모델 불변이다. UTF-8 strict·한국어 재독출과 보호 검사는 [최종 보호 기록](../../verification/round-07-protections.json)에 보존한다.\n'
    path=runtime.ROOT/'docs/ai/results/ROUND-07.md';path.write_text(text,encoding='utf-8');assert path.read_text(encoding='utf-8')==text and '\ufffd' not in text
    print(json.dumps(dict(gates=gates,levels=len(pdf),confirmation_complete=True),ensure_ascii=False,indent=2))


if __name__=='__main__':main()
