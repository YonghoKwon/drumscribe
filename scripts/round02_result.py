"""Write ROUND-02's result from verified aggregates, never from score contents."""
import json,subprocess,sys
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app import runtime
ROOT=runtime.ROOT
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def f(n):return f'{n:.6f}'
def triple(row):return '/'.join(f(row['grid_f1'][k]['f1']) for k in ('kick','snare','hat'))
def micro(report):return f(report['micro']['f1'])
def detail(row):return '/'.join(f(row[k]['f1']) for k in ('crash','ride','open_hat','closed_hat','tom'))

r=load(ROOT/'docs/verification/round-02-final.json')
auto=r['real_after'];band=r['real_band_fallback'];old=r['real_before']
head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
commits=subprocess.check_output(['git','log','--reverse','--format=%h %s','2e22b6b..HEAD'],text=True).strip().splitlines()
lines=[
'즉시 보고: ROUND-02 A→B→C→D 실행 완료. G1/G2/G5/G6 및 R1/R4 PASS. G3/G4/G7, R2/R3/R5 FAIL. 자동 모드는 실전 두 영상을 모두 오판했으며, 수동 band fallback에서도 Lv2 킥 목표는 미달이다. 기준은 낮추지 않았다.',
'', '# ROUND-02 실행 결과', '',
f'- 기록: {datetime.now():%Y-%m-%d %H:%M:%S} KST. 작업 브랜치 `feat/round-02-real-songs`; 보고 직전 구현·검증 HEAD `{head}`.',
'- 최신 origin/main `2e22b6b`로 로컬 main을 fast-forward한 뒤 브랜치를 만들었다. 지시서는 원문 그대로 `6caf9f8`에 먼저 커밋·push했다. PR 생성·병합은 하지 않았다.',
'- 모든 GPU 추론과 전체 테스트는 순차 실행했다. 사용자 8000번 서버 PID 63968을 유지했고, 검증 서버는 빈 포트와 별도 작업 폴더를 사용했다.',
'- 아래 R 게이트의 “후”는 기본 자동 모드다. 수동 band 결과는 별도 보조 열이며 기본 자동 모드 실패를 대체하지 않는다.',
'', '## 게이트 전후', '',
'| 게이트 | ROUND-01 최종 또는 B 기준 | ROUND-02 후 | 판정·고정 기준 |',
'|---|---|---|---|',
f'| G1 | 38 passed | {r["G1"]["passed"]} passed, {r["G1"]["seconds"]:.2f}s | PASS, 전체 테스트 |',
f'| G2 | HTTP 200 | HTTP {r["G2"]["http"]} | PASS, 실제 검증 서버 curl |',
f'| G3 | {micro(r["G3"]["before"])} | {micro(r["G3"]["after"])}; 곡평균 {f(r["G3"]["after"]["track_mean_f1"])} | FAIL, micro≥0.85/각≥0.75/평균≥0.80 |',
f'| G4 | {micro(r["G4"]["before"])} | {micro(r["G4"]["after"])}; 곡평균 {f(r["G4"]["after"]["track_mean_f1"])} | FAIL, micro≥0.75/각≥0.65/평균≥0.70 |',
f'| G5 | 28곡 마디 길이 오류0 | {r["G5"]["tracks"]}곡/{r["G5"]["measures"]}마디 오류{r["G5"]["errors"]} | PASS, 모든 마디 각 성부 길이4/4 |',
'| G6 | 실제 모델 WAV·MP3 2/2 | 실제 모델 WAV·MP3 2/2, 보정 raw SHA 보존 | PASS, 모델 mock 없음 |',
f'| G7 | {detail(r["G7"]["before"])} | {detail(r["G7"]["after"])} | FAIL, crash/ride/openHH/closedHH/tom 각각≥0.60 |',
f'| R1 | Lv1/Lv2 +0.115629%/+0.115629% | {auto[0]["tempo_error_percent"]:+.6f}%/{auto[1]["tempo_error_percent"]:+.6f}% | {r["real_gates"]["R1"]}, 각각±2% |',
f'| R2 | 연주구간 환산102/102마디(+1/+1), 강박오차6.650/6.650s | 실제 기보 {auto[0]["measure_count"]}/{auto[1]["measure_count"]}마디(+3/+3); 강박오차 {auto[0]["first_downbeat_error_seconds"]:.6f}/{auto[1]["first_downbeat_error_seconds"]:.6f}s | FAIL, 연주 기준101마디±2/강박≤0.168539s |',
f'| R3 | Lv2 K/S/H {triple(old[1])} | {triple(auto[1])} | FAIL, K≥0.80/S≥0.80/H≥0.65 |',
f'| R4 | 빔0/0, 2성부, 문제 쉼표 마디0%/0% | 빔 {r["readability"][0]["after"]["beams"]}/{r["readability"][1]["after"]["beams"]}, 2성부, 문제 마디0%/0% | PASS, 빔 있음/2성부/연속 낱개16분쉼표3개 마디≤5% |',
f'| R5 | 자동 모드 미구현(정확도 미측정) | {r["auto"]["correct"]}/{r["auto"]["total"]}; 평가28/28, 실전0/2 | FAIL, 30/30 필요 |',
'', 'G3/G4 micro-F1은 ROUND-01 최종값보다 모두 높다. 전체 게이트 통과를 뜻하지 않는다. G7의 오픈 하이햇·탐은 오히려 낮아졌다. 약한 타격을 제거하거나 ±50ms·같은 클래스·일대일 매칭을 바꾸지 않았다.',
'', '## A: 모델 독립 정답과 보호', '',
'- PyMuPDF 1.26.7로 승인된 PDF 3개만 렌더링했다. 영상도 지정된 Lv1/Lv2 2개만 읽었다. 같은 폴더의 다른 파일은 열지 않았다.',
'- Lv1 88마디, Lv2 82마디를 모든 구조 구간에 걸쳐 모델 출력 전에 정했다. 애매한 고유 필과 비정량 꾸밈음은 사전에 표시했다. 이후 마디를 다시 고르거나 정답을 수정하지 않았다.',
'- PDF에는 전체105마디가 있고 마지막4마디는 기보된 쉼이다. 실제 연주 비교 기준은 101마디다. 영상의 앞 타이틀·효과음/카운트와 끝 감쇠·엔드카드를 구분했다. 영상 제목·표시 악보로 각 레벨을 확인했다.',
'- 첫 강박 기준6.650s의 수기 판독 불확실성은±0.025s다. 16분 스윙 표기는 확인했으며, 패턴 점수는 정답 BPM/강박으로 정렬한 정확한 16분 격자·악기 family 집합 비교다. 애매한 flam 선행음만 사전 제외하고 본음은 유지했다.',
'- 정답·이미지·추출 음원·API 업로드/분리 stem·생성 악보·비교 이미지는 전부 `var/real/`에만 있다. 이 보고서에는 수치만 기록했다. 원본5개와 독립 정답 SHA가 시작과 종료에 동일하다.',
'- 정답 동결 근거: [reference freeze](../../verification/round-02-reference-freeze.json), [보호 검사](../../verification/round-02-protections.json).',
'', '## B: 수정 전 실전 차이와 원인', '',
'- 현재 main의 band 경로에서 둘 다 BPM89.102909, 전체106마디(기보105 대비+1), 첫 강박0초였다. 실제 연주 구간으로 환산하면102마디(+1)이며, 첫 강박오차6.650s가 주요 정렬 실패다. B 종료 직후 진행 파일 맨 위에 전 악기 F1과 함께 즉시 보고한 뒤 C로 넘어갔다.',
'- 절반·두 배 템포 오류는 이 두 곡에서 확인되지 않았다. BPM보다 시작 구간과 첫 강박·채보 누락/오분류·기보 모양이 큰 문제였다.',
'- 같은 ADT로 혼합 원음/분리 stem을 비교했다. 분리 전후 차이는 분리의 영향을 보여 주지만 깨끗한 실전 드럼 정답 stem이 없으므로 분리 손실과 모델 오류의 인과를 완전히 분리하지는 못한다.',
'', '| 레벨 | 원음 K/S/H F1 | 분리 K/S/H F1 | 원음→분리 이벤트/기보 제외 수 |',
'|---|---|---|---|']
for i in range(2):
    direct=load(runtime.VAR/f'real/shutdown/lv{i+1}/baseline/direct/result.json')['metrics']
    lines.append(f'| Lv{i+1} | {triple(direct)} | {triple(old[i])} | {direct["events"]}→{old[i]["events"]} / {direct["omitted_events"]}→{old[i]["omitted_events"]} |')
lines += ['', '분리 뒤에도 남는 킥·햇 누락과 라이드 오분류는 정답 정렬 후 격자 점수에서도 확인된다. 양자화·그리기 오류는 raw onset 게이트와 별도로 확인했다. 이전 기보는 2성부 길이는 맞았지만 모든 타격을 낱개16분음표로 만들어 빔이 없었다.',
'', '## C: 구현과 선택', '',
'1. `auto/drums/band`와 auto 기본값을 API/화면에 적용했다. 한 번의 htdemucs 결과에서 비드럼 stem 에너지/전체 stem 에너지>0.20이면 band다. 비율·stem별 에너지·선택 경로를 상태에 남긴다. 색·배치·문구 톤은 유지하고 선택지만3칸으로 맞췄다.',
'2. beat-this final0를 재시도했으나 공식 체크포인트 HTTP500이 재현됐다. 타격 자기상관·백비트·크래시 강박 후보를 비교했다. 선택 데이터에서 자유로운 절반/두 배 후보의 평균 상대 BPM오차48.382%가 librosa33.306%보다 나빠 채택하지 않았다. librosa 템포 범위를 타격으로 정밀화하는 drum-refine32.926%를 채택했다. Lv2는 선택에 쓰지 않았다.',
'3. 박 단위 빔, 16분 타격이 없는 마디의8분 표기, 쉼표 병합, 손 위/발 아래 줄기, 두 성부, 4마디 MusicXML 줄바꿈을 구현했다. 실제 렌더러가 조기 줄바꿈하는 문제도 발견해 화면 폭에 맞게 확대율을 조정했다. 데스크톱/375px 모두 실제 시스템 `[4,4,4,1]` 확인. 연속 같은 마디도 그대로 그린다.',
'4. 키트 밖 출력은 기보하지 않고 전체/악기별 개수를 상태와 JSON에 남긴다. 원시 이벤트는 유지한다.',
'5. tau-0.8/원문턱값을 유지한1.28초 겹침 추론, 진폭 signed-sqrt 압축+원파형 onset 확인 2차 검출, ADTOF 기본3종+ADT 세부 결합을 구현·비교했다. 2차 검출도 기존 검출 문턱값을 낮추지 않는다. 무음/near-zero는 증폭하지 않는다.',
'', '| 선택 후보 | 고정 선택 절반 pooled 3종 micro-F1 |', '|---|---:|']
selection=load(ROOT/'docs/verification/round-02-candidates-selection.json')
for name,score in selection['summary'].items():lines.append(f'| {name} | {f(score["f1"])} |')
lines += ['', '- 선택은 REVIEW-B와 같은 SHA256(performance) parity 분할이며 pooled 선택 micro-F1만으로 `weak`를 채택했다. 검증 절반을 보고 다시 고르지 않았다.',
f'- 선택: {f(r["splits"]["selection"]["before"]["f1"])}→{f(r["splits"]["selection"]["after"]["f1"])}. 검증: {f(r["splits"]["holdout"]["before"]["f1"])}→{f(r["splits"]["holdout"]["after"]["f1"])}. 후보 예측과 실제 제품 경로가 선택15곡 모두 정확 일치했다.',
'- 기본 weak는 ADT만 사용한다. ADTOF는 기본 꺼짐이며 `adtof_enabled`로 제어한다. 실제 고정 가중치를 strict load하여131개 이벤트가 REVIEW-B와 일치함을 확인했다. 비상업 CC BY-NC-SA4.0 및 포트 자체 이용허락 불확실성을 README에 명시했다.',
'- 라이드 매핑을 다시 완화하지 않았다. 모델 토큰 반복/한도·누락이 주요 기존 진단이며 겹침을 시도했지만 라이드686개 중TP114, FN572로 여전히 취약하다. 모델 학습/미세조정은 수행하지 않았다.',
'- MusicXML 직접 작성은 ROUND-01의 music21 악기 병합 문제에 대한 기존 예비안을 유지했다. PDF 렌더러 설치는 성공했으며 다른 PDF 예비안은 쓰지 않았다.',
'- 구현 근거: [OSMD 공식 4마디 규칙·폭 부족 시 확대율 조정](https://opensheetmusicdisplay.org/blog/osmd-1-9-0-released/), [화면 실측](../../verification/round-02-four-bar-layout.json).',
'', '## D: 실전 자동/수동 band를 분리한 결과', '',
'자동 판정은 드럼20/20·합성 밴드8/8을 맞혔지만 실전 Lv1 ratio0.169572/Lv2 ratio0.161801이 고정0.20 아래라 두 영상을 모두 drums로 오판했다. R5는28/30 FAIL이며 값을 낮추거나 다른 분모로 바꿔 통과시키지 않았다.',
'', '| 레벨·구성 | BPM | 실제 기보 마디 | 첫 강박 오차(s) | 킥/스네어/햇 F1 | 기보 제외 |', '|---|---:|---:|---:|---|---:|']
for i in range(2):
    for label,row in [('B 기존 band',old[i]),('기본 auto',auto[i]),('수동 band fallback',band[i])]:
        lines.append(f'| Lv{i+1} {label} | {f(row["tempo"])} | {row["measure_count"]} | {f(row["first_downbeat_error_seconds"])} | {triple(row)} | {row["omitted_events"]} |')
lines += ['', '기존 B의106은 무연주 앞뒤를 포함한 전체 악보다. 후의104/102는 제품이 추정한 연주 구간이다. R2 판정은 A에서 미리 정한 실제 연주101마디를 사용한다. 전체 기보105마디와 연주101마디를 섞어 PASS로 바꾸지 않았다.',
'', '| 레벨 | 악기 | 기존 band F1(n) | 기본 auto F1(n) | 수동 band F1(n) |', '|---|---|---|---|---|']
for i in range(2):
    for key in ('kick','snare','hat','crash','ride','tom'):
        values=[f'{f(x["grid_f1"][key]["f1"])} ({x["grid_f1"][key]["reference"]})' for x in (old[i],auto[i],band[i])]
        lines.append(f'| Lv{i+1} | {key} | '+ ' | '.join(values)+' |')
lines += ['', '라이드 정답n=0인 실전 구간에서 F1=0은 예측 FP가 있다는 뜻이다. 라이드를 잘 맞혔다고 주장하지 않는다. 수동 band는 강박·마디·하이햇을 개선하지만 Lv2 킥0.731293<0.80이라 R3를 통과하지 못한다.',
'', '## 세기 구간별 검출률', '',
'전체 정답을 먼저 같은 세부 클래스·±50ms 일대일 매칭한 뒤 정답 MIDI velocity로 나눴다. 약한 정답도 모두 포함하며 구간별로 예측을 재사용하지 않았다.',
'', '| 세트 | 세기 | 전 TP/정답(재현율) | 후 TP/정답(재현율) |', '|---|---|---|---|']
for name,pair in r['velocity'].items():
    for bucket,a in pair['before'].items():
        b=pair['after'][bucket]
        lines.append(f'| {name} | {bucket} | {a["tp"]}/{a["reference"]} ({100*a["recall"]:.2f}%) | {b["tp"]}/{b["reference"]} ({100*b["recall"]:.2f}%) |')
lines += ['', '## 실행·검증 증거', '',
'- `python scripts/round02_validate.py`: 실제 새 제품 추론 G3/G4, G7 캐시 집계, 전곡 기보, `pytest -q`를 순차 실행. G3/G4/G7 CLI는 실제 FAIL 종료1이다. [명령·시간](../../verification/round-02-commands.json).',
'- 최초 시도는 main의 정답 JSON LF 체크아웃과 manifest의 과거 CRLF 바이트 해시 차이로 중단됐다. 정답/manifest는 수정하지 않고 줄바꿈만 다른 동일 바이트 내용을 검증하게 고쳤다. 음표·velocity·들여쓰기 변화는 계속 거부하는 회귀3개를 통과했다. [최초 중단](../../verification/round-02-first-attempts.json).',
'- `python var/real/acceptance.py`, `python var/real/acceptance.py band`: 별도 실제 HTTP 서버로 각2곡 업로드, auto 결과와 수동 band 결과를 별도 저장. 보정 전후 raw SHA 보존.',
'- `python scripts/round02_auto_check.py`:30개 고정 모드 판정. 실제 R5 FAIL 종료1. 나머지 확인 명령은 [기록](../../verification/round-02-remaining-commands.json).',
'- `python scripts/round02_browser_smoke.py`: 실제 WAV·MP3 업로드/보정/원시 SHA/OSMD/인쇄 호출·CSS/375px/JS 예외0. 이후 화면만 수정하고 `python scripts/round02_layout_check.py`로 완료 작업을 재사용해 실제4마디 배치를 재확인했다. [브라우저](../../verification/round-02-browser.json), [4마디](../../verification/round-02-four-bar-layout.json), [ADTOF 실검증](../../verification/round-02-adtof-probe.json).',
'- 실제 곡의 동일4마디 나란히 비교4개는 `var/real/shutdown/compare/lv{1,2}[-band]-bars2-5.png`에만 저장했다. 비교 이미지는 이 문서나 Git에 넣지 않았다. 문서에 커밋한 화면은 공개 평가 음원/합성 기보 fixture에 한정했다.',
'- 자동 수치 전체: [최종 숫자](../../verification/round-02-final.json). 픽셀 이미지 직접 확인을 마쳤다. 실제 프린터·iPhone/iPad Safari는 검증하지 않았다.',
'', '## 보호와 남은 우려·사용자 결정', '',
'- main은2e22b6b 유지. `docs/ai/instructions/`의 기존 내용, ROADMAP, 평가 목록·정답, 원시 매칭 함수·허용 오차·게이트 수치는 불변이다. 지시서 ROUND-02 SHA256은 D249286A90B0F9E1461010A54E1D0A2EAD4E124E310B2B10B663C3260EAC9003로 동일하다.',
'- 원본5개 수정·이동·삭제 없음. 저작물 사본/파생물·음원·가중치·MIDI·비밀정보 커밋 없음. 전역PATH/방화벽/인증서/기존 다른 conda 환경 변경 없음. 새 패키지는 전용 drumscribe의 PyMuPDF와 잠금 반영뿐이다.',
'- 실행 중 외부에서 생긴 미추적 `docs/ai/instructions/ROUND-02-FIX-A.md`는 열거나 수정·스테이징·실행하지 않고 보존했다. 이번 결과의 실행 범위는 ROUND-02다.',
'- **결정 필요:** 자동 모드의 실전 오판을 해결하기 전까지 수동 band를 사용할지, 다음 승인 회차에서 자동 판정과 실제 킥 누락을 더 개선할지. 이번에는 고정 문턱값을 낮추거나 검증 Lv2/holdout을 보고 후보를 다시 고르지 않았다.',
'- **품질 잔여:** G3/G4/G7 미달, 기본 auto의 R2/R3/R5 미달, G7 오픈햇/탐 일부 악화, 실전 킥 누락. 0~31 검출률은 개선됐지만 드럼24.29%/밴드26.22%로 낮다. 필/꾸밈음 일부 수기 정답 제외 및 긴 쉼을 가장 긴 연주 구간으로 다루는 휴리스틱의 한계가 남는다.',
'- **사용자 확인:** iPhone/iPad Safari 업로드·녹음·실기기 악보, 실제 인쇄, 방화벽·인증서 신뢰. 모델 학습·미세조정·공용 배포·PR·merge는 하지 않았다.',
'- **기존 서버 적용:** 보존한8000번 PID63968의 `/health`는 여전히 이전 `librosa` 백엔드다. 새 백엔드를 사용하려면 사용자가 편한 시점에 서버를 재시작해야 한다. Codex는 그 서버를 종료하거나 재시작하지 않았다.',
'', '## push한 커밋', '',
'이 목록은 이 결과 문서를 생성하기 직전 HEAD까지다. 결과·최종 진행표 자체는 뒤의 보고 커밋에 들어간다.', '', '```text', *commits, '```', '']
(ROOT/'docs/ai/results/ROUND-02.md').write_text('\n'.join(lines),encoding='utf-8')
print('wrote',len(lines),'lines; gates',r['real_gates'])
