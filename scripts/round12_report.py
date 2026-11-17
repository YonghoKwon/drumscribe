"""Render ROUND-12 results from stored evidence only; never rerun confirmation."""
from scripts.round12_common import *
import xml.etree.ElementTree as ET
import numpy as np

def optional(name,default=None):
    p=OUT/name;return read(p) if p.exists() else default

def table(headers,rows):
    return '| '+' | '.join(headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+''.join('| '+' | '.join(str(v) for v in row)+' |\n' for row in rows)+'\n'

def f(x):return '미검증' if x is None else f'{x:.3f}'
def verdict(ok):return 'PASS' if ok else 'FAIL'
def counted(rows,expected,key='pass'):
    if len(rows)!=expected:return '미검증'
    return verdict(all(r.get(key,False) for r in rows))

def gates(s,real,latency,expected_s,expected_r,expected_l):
    rows=[]
    for mode,label in [('target','T1 목표 BPM'),('local','T1 내 흐름')]:
        good=sum(r['T1'][mode]['pass'] for r in s)
        rows.append([label,counted([r['T1'][mode] for r in s],expected_s),f'{good}/{expected_s}; 중앙값≤5ms·p95≤15ms·판정≥.97·BPM≤1 전체'])
    rows.append(['T2',counted(real,expected_r),f'{sum(r.get("pass",False) for r in real)}/{expected_r}; 기존 악보 ±50ms 1:1, 소리 시작 대비 ≤10/25ms·재현율≥.90'])
    rows.append(['L1',counted(latency,expected_l),f'{sum(r.get("pass",False) for r in latency)}/{expected_l}; 실제 속도 전체 파일·두 화면, p95 최대 '+f(max([r['p95_ms'] for r in latency if r.get('p95_ms') is not None],default=None))+'ms'])
    return rows

def synthetic_table(s):
    rows=[]
    for r in s:
        for mode in ('target','local','ideal','estimated_phase'):
            if mode not in r['T1']:continue
            m=r['T1'][mode]
            rows.append([r['seed'],r['sample_rate'],mode,f(m['median_ms']),f(m['p95_ms']),f(m['agreement']),f(m['steady_bpm_max_error']),verdict(m.get('predictor_pass',m['pass']))])
    return table(['시드','Hz','기준','중앙값 ms','p95 ms','판정','BPM 표시 최대오차','판정'],rows)

def main():
    standard=optional('synthetic-tuning.json',[]);legacy=optional('synthetic-legacy.json',[]);s=standard+legacy
    real=optional('real-current.json',[])+optional('real-anigeunde.json',[]);latency=optional('latency-tuning.json',[])
    room=optional('room.json',[]);clock=optional('pichailban-clock.json',[])
    core=optional('core-ui.json',{});extra=optional('extra-ui.json',{});natural=optional('natural-ui.json',{});cal=optional('calibration-ui.json',{})
    xml=OUT/'pytest-final.xml';cases=ET.parse(xml).findall('.//testcase') if xml.exists() else []
    bad=[c for c in cases if c.find('failure') is not None or c.find('error') is not None or c.find('skipped') is not None]
    names=[c.attrib['name'] for c in cases if c not in bad]
    freeze_path=ROOT/'docs/ai/results/ROUND-12-freeze.json';freeze=read(freeze_path) if freeze_path.exists() else {}
    ledger=optional('confirmation.json',{});cs=optional('synthetic-F.json',[]);cr=optional('real-confirmation.json',[]);cl=optional('latency-confirmation.json',[])
    text='# ROUND-12 결과\n\n'
    text+='**최종 정확도 수용은 미완료다.** 구현·측정·실제 서버 headless 검사와 물리 마이크 수용을 구분한다. 문턱·허용오차·매칭·기존 테스트 기대값을 낮추지 않았다.\n\n'
    text+='A→B→C→D를 수행했다. C의 검출 후보는 다른 곡의 시각 오차 회귀로 기각했고 검출기 원본을 유지했다. BPM·내 흐름·방 합성의 미달은 FAIL이다.\n\n'
    text+=f'구현 동결: `{freeze.get("code_commit","아직 동결 전")}`. 확인용 상태: **{ledger.get("status","미사용")}**. 실행 장부가 있으면 재실행하지 않는다.\n\n'
    text+='## 변경·정답 정의\n\n'
    text+='측정 전 정의는 [ROUND-12-method.md](ROUND-12-method.md), 첫 정의 커밋 `52cb615`, B2 상한 보완 커밋 `3361f5d`다. 정속은 각 템포 구간의 첫 8박을 뺀 나머지 전체 20ms trace이며 무음도 포함한다. 기존 경계 한 표본 결과도 JSON의 legacy_boundary_bpm_error로 보존한다. 더 엄격한 전체 구간 정의를 전후 동일하게 사용한다.\n\n'
    text+='앱은 8박의 반박 뼈대를 강건 회귀하고, 같은 기울기·현재 위상을 지지할 때만 16·24·32박으로 늘린다. 드문 16분 타격이 반박 뼈대를 바꾸지 않게 시계 추정과 판정 격자를 분리했다. 화면은 소수 첫째 자리·0.5 BPM 유지 규칙, 판정은 반올림 전 시계다. 내 흐름의 시험 중 설명을 유지했고 app-shell.css·탭·stage·transport·설정 시트·보정 fieldset 구조는 그대로다.\n\n'
    text+='B 정답은 생성기의 무작위 음별 어긋남을 더하기 전 연주자 시계 대비 최근접 선택 격자 offset이다. 현재 타격은 먼저 판정하고 그 뒤 다음 예측에 반영한다. 최초 평균 위상 추정 benchmark는 최적 상한이 아님을 확인해 estimated_phase로 보존했다. ideal은 같은 시작 시각·BPM과 허용된 곡선 모양을 적분하며 생성기 clock 배열·seed·현재/미래 타격으로 시계를 맞추지 않는다. 실제 앱에는 곡선 사전정보가 없다. 이 상한의 통과는 미지 곡선의 일반 추정을 보장하지 않는다.\n\n'
    before=optional('baseline-fixed.json',[]);by={(r['seed'],r['sample_rate']):r for r in before};comparison=[]
    for r in standard:
        b=by.get((r['seed'],r['sample_rate']))
        if not b:continue
        a=r['T1']['local'];old=b['T1']['local']
        comparison.append([r['seed'],r['sample_rate'],f(old['median_ms'])+' → '+f(a['median_ms']),f(old['p95_ms'])+' → '+f(a['p95_ms']),f(old['agreement'])+' → '+f(a['agreement']),f(old['steady_bpm_max_error'])+' → '+f(a['steady_bpm_max_error'])])
    text+='## 전후 비교 (동일 C·D·E 18조건)\n\n'+table(['시드','Hz','내 흐름 중앙값 ms','내 흐름 p95 ms','판정','정속 BPM 최대오차'],comparison)
    text+='이전은 ROUND-10 저장 검출·trace를 새 정속 정의로 재산출했고 이후는 같은 입력의 현재 모듈이다. 별도로 A·B seed의 현재 표준분포 재생성 12조건과 이전 원본 PCM 13조건(7007·A·B)을 모두 평가했다. 서로 다른 생성 분포의 전후 수치로 섞어 비교하지 않는다.\n\n'
    text+='## B2 이상적 인과 상한 (조정용 표준분포 30조건)\n\n'
    bound=[]
    for mode in ('ideal','estimated_phase','local'):
        rows=[r['T1'][mode] for r in standard if mode in r['T1']]
        if rows:bound.append([mode,f(min(r['median_ms'] for r in rows))+'~'+f(max(r['median_ms'] for r in rows)),f(min(r['p95_ms'] for r in rows))+'~'+f(max(r['p95_ms'] for r in rows)),f(min(r['agreement'] for r in rows))+'~'+f(max(r['agreement'] for r in rows)),sum(r.get('predictor_pass',r['pass']) for r in rows),len(rows)])
    text+=table(['예측기','중앙값 ms','p95 ms','판정','통과','조건'],bound)
    text+='ideal 통과는 B2의 오차·판정 3기준이며 앱의 BPM 표시 게이트를 대체하지 않는다. 평균 위상 추정기의 FAIL을 원리적 불가능으로 해석하지 않는다. 검출 누락·추가 타격도 일치율 분모에 포함한다.\n\n'
    common=[['G1',verdict(bool(cases) and not bad),f'{len(cases)}검사; 실패·오류·건너뜀 {len(bad)}'],['G2',verdict(core.get('pass',False)),'격리 HTTP /health200, headless Chrome'],['G5',verdict('test_all_evaluation_songs_have_complete_measures' in names),'기존 공개 28곡 MusicXML 마디 길이 검사'],['G6',verdict(sum(n.startswith('test_real_upload_to_musicxml_and_rescore_without_retranscription') for n in names)==4),'실제 모델 API 업로드→MusicXML→재기보 4경로'],['T4',verdict(core.get('checks',{}).get('T4',False)),'44.1/48kHz × 4/8/16분; 클릭만 입력 타격0'],['U1',verdict(core.get('pass') and extra.get('passed') and natural.get('pass_') and cal.get('pass_')),'1280/390px 기본·반복·기록·자연 스크롤·자동/수동 보정'],['C2',counted(room,4),f'{sum(r.get("pass",False) for r in room)}/4; 지연 보정 뒤 목표 T1 전체 기준']]
    tg=common+gates(s,real,latency,43,38,38)
    text+='## 조정용 게이트\n\n'+table(['게이트','결과','근거'],tg)
    text+='## 확인용, 1회\n\n'
    text+=f'F·유다빈밴드 Letter Lv1~3는 동결·푸시 뒤 배타 장부로 한 캠페인만 허용한다. 상태 {ledger.get("status","미사용")}; 완료 단계 {len(ledger.get("completed",[]))}, 오류 {len(ledger.get("errors",[]))}. 시작 {ledger.get("started","미사용")}, 종료 {ledger.get("ended","미종료")}.\n\n'
    cg=gates(cs,cr,cl,6,6,6)
    text+=table(['확인용, 1회 게이트','결과','근거'],cg)
    text+='Letter 참값은 사람 검수가 없는 PDF 가져오기 결과 + 원본 믹스 소리 시계다. PDF 구조 오류·마디 별칭·독립 소리 시작점 선택 오류가 남을 수 있으며 완전한 사람 정답으로 주장하지 않는다. 확인용 뒤 재조정·재선택·재측정은 없다.\n\n'
    text+='## C 영상 소리 시작·재현율\n\n'
    text+='각 악보 타격 ±50ms에서 앱 검출과 독립인 RMS 상승 시작을 찾는다. 악보와 검출의 기존 ±50ms 전역 최근접 1:1 및 30ms 묶음은 유지한다. 선택 불능 참도 분모에 남긴다. 가까운 타격·반주가 강하면 다른 상승점을 고를 수 있어 p95가 커지며, 이는 별도 사람 onset 검수가 필요한 한계다.\n\n'
    rr=[]
    for label,rows in [('조정용',real),('확인용, 1회',cr)]:
        for r in rows:rr.append([label,r['song'],r['level'],r['sample_rate'],f(r['recall']),f(r['grid']['median_ms']),f(r['median_ms']),f(r['p95_ms']),r['unresolved'],verdict(r['pass'])])
    text+=table(['역할','곡','Lv','Hz','재현율','격자 중앙값 ms','소리 중앙값 ms','소리 p95 ms','미해결','T2'],rr)
    text+='피차일반의 +40ms는 분리 모델의 일괄 지연보다 정답 시계 문제를 지지한다. 모든 레벨의 독립 킥/스네어 신호 템플릿 상관 최적값은 +44ms, 원본 믹스↔분리 파형 지연 중앙값은 0ms다. 기존 상관 정책은 반 16분음표(44.643ms) 미만 보정을 0으로 유지해 +44ms가 남았다. 실제 드러머 흔들림과 파형 선택 차이도 존재하므로 모든 음이 정확히 +44ms라고 주장하지 않는다.\n\n'
    text+=table(['Lv','믹스 소리-격자 ms','분리 소리-격자 ms','파형 믹스↔분리 지연 ms','신호 템플릿 보정 ms','기존 적용 ms'],[[r['level'],f(r['mix_sound_grid_median_ms']),f(r['stem_sound_grid_median_ms']),f(r['mix_stem_lag_median_ms']),f(r['spectral_template_offset_ms']),f(r.get('legacy_applied_ms'))] for r in clock])
    text+='보정은 `var/real/round12/clock/pichailban-lv{1,2,3}-correction.json`에 +0.044s 별도 저장했다. 원본 정답과 주 T2 매칭은 수정하지 않았다.\n\n'
    strata=optional('missed-strata.json',[]);agg=[]
    for dim in ('family','strength','gap'):
        selected=[r for r in strata if r['dimension']==dim and r['song'] in ('gaehwa','pichailban','hama') and not(r['song']=='hama' and r['level']==1)]
        for group in sorted({r['group'] for r in selected}):
            rows=[r for r in selected if r['group']==group];total=sum(r['truth'] for r in rows);missed=sum(r['missed'] for r in rows)
            agg.append([dim,group,total,missed,f(1-missed/total)])
    text+=table(['누락 층화','묶음','참','누락','재현율'],agg)
    text+='세기는 곡·레벨·표본율 내 RMS 3분위(약/중/강), 간격은 ≤120 / 120~250 / >250ms다. 악기 동시 묶음은 한 타격이다. 약한 타격·가까운 이웃의 누락 및 피차일반 시계 경계 누락을 확인했다. 검출 peakFraction .35 후보와 기존 타격 100ms 밖 보조 검출 후보는 재현율을 올리지만 타 곡의 소리 p95를 악화해 모두 기각했다. 제품 검출기 hash는 원본과 같아 기존 곡의 검출 수·재현율 하락은 0이다. C3 검출 개선은 미완료다.\n\n'
    text+='## D 실제 방 합성\n\n'
    text+='동일 녹음에 18/37/61ms 반사·90ms 감쇠 잔향·스피커 클릭·저역 생활 잡음을 더하고 25/60ms 지연을 주입했다. 별도 8클릭 자동 보정 뒤 같은 Worklet 공유 검출·목표 시계로 평가했다. 물리 마이크 시험은 아니다.\n\n'
    text+=table(['Hz','주입 ms','자동 보정 ms','지연 오차 ms','목표 중앙값 ms','목표 p95 ms','판정','BPM 오차','C2'],[[r['sample_rate'],r['delay_ms'],f(r['calibration']['latencyMs']),f(r['latency_error_ms']),f(r['T1']['target']['median_ms']),f(r['T1']['target']['p95_ms']),f(r['T1']['target']['agreement']),f(r['T1']['target']['steady_bpm_max_error']),verdict(r['pass'])] for r in room])
    text+='지연 자체는 맞지만 잡음·반사에 의한 추가 검출과 BPM이 남아 C2는 FAIL이다. T3·L3′는 ROUND-12 수용 게이트에서 빠졌으나 원래 수치·정답을 그대로 측정해 JSON에 보존했으며 통과로 주장하지 않는다.\n\n'
    text+='## 상세 합성\n\n'+synthetic_table(standard+legacy)
    text+='## 확인용, 1회 상세 합성\n\n'+synthetic_table(cs)
    text+='## 검증 범위·오류 보존·재현\n\n'
    text+='`var/qa/round12/`는 로그·수치·JUnit·headless 화면, `var/real/round12/`는 사용자 자료 파생물이다. 사용자 자료·데이터셋·모델·체크포인트는 커밋하지 않았다. 새로운 모델·패키지는 추가하지 않았다. GPU는 직렬이며 검증 HTTP/CDP 포트는 8800~8899다. Computer Use·시스템 설정 변경·PR·main 머지는 하지 않았다. 8000·main·outline의 파일/git 상태를 수정하지 않았고 main은 허용된 var만 읽었다. 검증 서버 종료 여부는 최종 audit.json에서 확인한다.\n\n'
    text+='최초 baseline 실행 일부에 변경 코드가 섞여 그 수치는 폐기하고 원래 저장 출력으로 전후 기준선을 재산출했다. 고정 CDP 포트에서 DevToolsActivePort 파일을 기다리던 실행기 오류와 자연 스크롤 실행기의 이전 모듈 포트 참조 오류는 로그를 보존하고 연결 경로만 수정했다. 같은 기대값으로 최종 검사했다. 기존 단위·API·악보 테스트 기대값은 바꾸지 않았다. 한국어 문구가 PowerShell 파이프에서 손상된 중간 진행 행은 UTF-8로 복원했다.\n\n'
    text+='조정용 재현: `python -m scripts.round12_measure`, `python -m scripts.round12_legacy`, `python -m scripts.round12_real`, `python -m scripts.round12_room`, `python -m scripts.round12_ui`, `python -m scripts.round12_calibration_ui`, `python -m scripts.round12_latency`. 이전 PCM/사용자 파생 캐시가 필요하다. 확인용 실행 명령은 반복하지 않는다. 보고서는 `python -m scripts.round12_report`로 저장 수치만 읽어 생성한다.\n\n'
    text+='남은 우려: BPM 최대오차≤1·내 흐름·약한 타격 재현율·방 잡음 추가 검출, 독립 소리 정답의 p95·PDF 정답 한계, 실제 마이크/스피커·아이폰 HTTPS·광학 화면 지연 미검증. 기준 재결정은 Claude/사용자 몫이며 본 세션은 기준을 유지했다.\n\n'
    import subprocess
    commits=subprocess.check_output(['git','log','--reverse','--format=%h %s','59960a6..HEAD'],text=True,encoding='utf-8')
    text+='푸시 이력(보고서 생성 시점, 최종 보고 커밋은 후속 이력):\n\n```text\n'+commits+'```\n'
    path=ROOT/'docs/ai/results/ROUND-12.md';path.write_text(text,encoding='utf-8');assert '\ufffd' not in text
    write(OUT/'gate-summary.json',dict(tuning=tg,confirmation=cg,freeze=freeze.get('code_commit'),confirmation_status=ledger.get('status','unused'),counts=dict(standard=len(standard),legacy=len(legacy),real=len(real),latency=len(latency))))
    print('report',len(text),'characters',len(s),'synthetic',len(real),'T2',len(latency),'L1')
if __name__=='__main__':main()
