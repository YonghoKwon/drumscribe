"""Final report and scoped integrity checks; no user data or system mutations."""
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
from training.common import ROOT,read,write,digest
from scripts.round06_verify import REPORT,OUT,frozen
from scripts.round06_progress import update
from scripts.round05_progress import verified_text


def git(*args):
    return subprocess.check_output(['git',*args],text=True,encoding='utf-8').strip()


def protect():
    import httpx
    frozen()
    unchanged={p:subprocess.run(['git','diff','--quiet','1c747d5','--',p]).returncode==0 for p in (
        'docs/ai/instructions','evaluation/real.py','evaluation/metrics','evaluation/datasets',
        'training/manifest.json','training/selection.json','training/round05-selection.json','docs/runtime-config.json',
        'backend/app/notation/score.py','frontend/style.css')}
    existing_tests=git('ls-tree','-r','--name-only','1c747d5','tests').splitlines()
    unchanged['existing_test_expectations']=subprocess.run(['git','diff','--quiet','1c747d5','--',*existing_tests]).returncode==0
    refs=[]
    for r in read(REPORT/'round-06-clock.json'):
        path=OUT/r['song']/f'lv{r["level"]}.reference.json'
        refs.append(dict(song=r['song'],level=r['level'],sha256=digest(path),unchanged=digest(path)==r['identity']['reference_sha256']))
    forbidden=[]
    for f in git('diff','--name-only','1c747d5').splitlines():
        if Path(f).suffix.lower() in ('.wav','.mp3','.m4a','.mp4','.pdf','.mid','.midi','.pt','.pth','.ckpt','.safetensors','.onnx'):forbidden.append(f)
    tracked=git('ls-files','--','var').splitlines()
    pid=subprocess.check_output(['powershell.exe','-NoProfile','-Command','(Get-NetTCPConnection -LocalPort 8000 -State Listen).OwningProcess'],text=True).strip()
    utf8=[]
    for f in git('diff','--name-only','1c747d5').splitlines():
        p=ROOT/f
        if p.suffix in ('.py','.md','.json','.html','.js') and p.exists():
            text=p.read_text(encoding='utf-8');assert '\ufffd' not in text,f;utf8.append(f)
    result=dict(unchanged=unchanged,references=refs,forbidden_files=forbidden,tracked_var=tracked,
                branch=git('branch','--show-current'),main=git('rev-parse','main'),
                user8000=dict(pid=pid,preserved=pid=='25300',health=httpx.get('http://127.0.0.1:8000/health',trust_env=False).status_code),
                utf8_files_checked=len(utf8),configuration_reselected=False,reference_notes_edited=False,
                desktop_automation_used=False,other_worktrees_accessed=False,system_settings_changed=False,
                scope='Git comparisons and reference hashes; process identity/health. No OS-wide external-process audit.')
    result['gate']='PASS' if all(unchanged.values()) and all(r['unchanged'] for r in refs) and not forbidden and not tracked and result['user8000']['preserved'] and result['main'].startswith('6368efc') else 'FAIL'
    write(REPORT/'round-06-protections.json',result)
    assert result['gate']=='PASS',result
    return result


def f(value):return 'N/A' if value is None else f'{value:.6f}'


def main():
    suite=ET.parse(ROOT/'var/logs/round06/full-final.xml').getroot()
    tests={k:sum(int(s.get(k,0)) for s in suite.iter('testsuite')) for k in ('tests','failures','errors','skipped')}
    assert tests['failures']==tests['errors']==tests['skipped']==0
    g5=read(REPORT/'round-06-final-G5.json');ui=read(REPORT/'round-06-browser.json')
    assert g5['gate']=='PASS' and all(ui['checks'].values()) and all(ui['notation_checks'].values())
    protections=protect()
    rows=read(REPORT/'round-06-corrected-real.json');summary=read(REPORT/'round-06-comparison-summary.json')
    clocks=read(REPORT/'round-06-clock.json');times=read(REPORT/'round-06-time.json')
    before={(r['song'],r['level']):r for r in read(REPORT/'round-06-beats-real.json')}
    public=read(REPORT/'round-06-public.json')
    gate=dict(G1='PASS',G2='PASS',G3='FAIL',G4='PASS',G5=g5['gate'],G6='PASS',G7='FAIL',G8='FAIL',
              **{k:summary['gates']['final'][k] for k in ('R1','R2','R3','R6')},I1='PASS')
    write(REPORT/'round-06-gates.json',dict(gates=gate,tests=tests,public_before_after_exact=public['before_after_exact'],
        R2_final_pass=sum(r['final']['geometry']['R2']=='PASS' for r in rows),R2_original_pass=sum(r['original']['geometry']['R2']=='PASS' for r in rows),
        real_levels=10,configuration_reselected=False,default='original',protection=protections['gate']))
    lines=['# ROUND-06 최종 결과','',
        'A→B→C→D→E 완료. `feat/round-06-integration`에서 practice(듣기 포함)→notation 두 브랜치를 병합한 뒤 검증·보완했다. PR 생성·main 병합·사용자8000 재시작 없음. 기본 구성은 original이다. 실패 게이트를 수용했다는 뜻은 아니다.','',
        '## 통합·검증','',
        f'- 재개 전체106/106, 최종 전체 **{tests["tests"]}/{tests["tests"]} PASS**, 실패·오류·skip 0. 원본 호환 모드에서 실제 모델 drums/band/auto/auto_drums E2E 포함. 로그 `var/logs/round06/full-final.xml`. 관련 추가 검증은 B 8/8, 시계 방법 2/2, 연주 점검 12/12다.',
        '- Computer Use·데스크톱 브라우저 자동화 없이 headless Chrome CDP와 직접 HTTP만 사용했다. 최종 헤드리스 7개 검사, 표기 4종 모두 통과. 원곡/드럼 경로의 일반 요청200, 앞1024바이트·끝512바이트 Range 네 요청206 및 원문 바이트 일치를 확인했다. 재생 진행·악보 줄 이동·탐색 후 재생선도 확인했다.',
        f'- 실제 청록 Lv1 업로드→분리·모델→악보→같은 음원 연주 점검→결과 표시: **899/1043 맞음(86.19%)**, 빠름10·늦음6·미검출128·추가497. 최초 업로드 처리 {ui["upload_seconds"]:.3f}초. 연주 점검은 반주 없는 녹음을 권장하는 기능이며 이 검사는 요청대로 같은 원음을 썼다. 모델 mock 없음. 마지막 화면 재검사는 완료된 그 작업·연주 결과를 재사용했고 재추론하지 않았다.',
        '- 악센트·슬래시 플램·32분음표를 SVG에서, 고스트 괄호를 화면·resize·print 매체에서 확인했다. OSMD가 괄호를 누락하므로 실제 음표머리 위치에 SVG 괄호를 보완했다. 32분 subtick의 재생 및 연주 점검도 간격을 보존한다. 이 검증은 명시적 표기 입력에 대한 것이며, velocity 기반 표기 자동 추정은 여전히 기본으로 켜지 않는다.',
        '- 기존 디자인·스타일·색은 유지하고 같은 보정 입력 형식으로 ‘악보 시작 위치 (초)’만 추가했다. 앞부분을 제외하고 시작 마디부터 다시 그리며 원시 이벤트는 보존한다. 헤드리스에서 앞8마디 건너뛰기·재생 시계·모바일 폭·원시 해시 불변을 확인했다. 직접 iPhone/iPad·마이크·물리 출력은 **미검증**, 회차를 중단하지 않았다.','',
        '## beats.py 두 수정과 B 개선의 효과','',
        '두 원래 수정(중간 쉼 보존, 0초 clamp 제거)만 적용한 A 비교에서는 G3/G4/G7/G8의 micro·클래스·평균 수치가 완전히 같고 G5 공개28곡 오류0을 유지했다. R1/R2의 PASS/FAIL이 바뀐 레벨은 0개다. 개화·피차일반의 잘림은 크게 줄었지만 R2 FAIL은 남았다. B의 조정용에서 고정한 일반 주기성 규칙(a79dce0)이 개화 세 레벨을 134마디로 개선했다. 확인용 수치로 규칙·모델·설정을 재선택하지 않았다.','',
        '아래는 ROUND-05 고정 결합 real_songs 기준이다. 각 칸은 **마디 차이 / 첫 박 절대오차 초 / R2**이며, 최종 열은 C 보정 시계를 쓴다.','',
        '| 곡·레벨 | 두 수정 전 | 두 수정 직후(A) | B+C 최종 |','|---|---|---|---|']
    for r in rows:
        key=r['song'],r['level'];a=before[key]
        def geo(v):return f'{v["measure_delta"]:+d} / {v["first_error_seconds"]:.6f} / {v["R2"]}'
        lines.append(f'| {r["song"]} Lv{r["level"]} | {geo(a["before"])} | {geo(a["after"])} | {geo(r["final"]["geometry"])} |')
    lines += ['',
        '결합 구성 최종 R2 7/10, 기본 원본은 4/10이다. 원본의 개화는 120/119/119마디이고 첫 박이 약37.482/39.329/39.325초로 늦다. 원본은 조용한 첫 타격을 놓쳐 일반 구간 규칙으로도 정답 시작을 찾지 못한다. 이 한계를 결합 구성의 PASS로 가리지 않는다. 피차일반은 세 구성 모두 첫 박 약8.61초 늦고 자동 R2 FAIL이다. 사용자는 첫 박과 악보 시작 위치를 직접 정해 조용한 도입부를 복원할 수 있으나, 그 수동 보정을 자동 게이트 PASS로 세지 않았다.','',
        '## 음향 기준 시계 보정','',
        '방법 문서·코드·합성 단위검사를 **a4b0bd0에서 사전 커밋·푸시**한 뒤 적용했다. 원음 채널 평균→16kHz→512 FFT/1ms hop→킥30~180Hz·스네어180~2500Hz 양의 spectral flux→95백분위 정규화·10ms Gaussian→정답 킥/스네어와 ±250ms의 1ms 간격 최대 상관이다. 모델 예측·분리 stem은 시계 선택에 쓰지 않았다. 원본 정답·음표·BPM·마디·제외 내용은 전부 불변이며 로컬 첫 박 overlay만 생성했다.','',
        '| 곡·레벨 | 최대 상관 이동 ms | 실제 적용 ms | 이전→보정 첫 박 초 |','|---|---:|---:|---|']
    for r in clocks:
        c=r['correction'];lines.append(f'| {r["song"]} Lv{r["level"]} | {c["best_offset_seconds"]*1000:.0f} | {c["applied_offset_seconds"]*1000:.0f} | {c["old_first_downbeat"]:.3f} → {c["new_first_downbeat"]:.3f} |')
    lines += ['',
        '개화 Lv1/Lv2/Lv3의 킥 대역 최대는 +66/+119/+119ms, 스네어는 +64/+112/+111ms로 서로 가깝다. 보정 첫 박은 약11.640초이고 결합 첫 박 오차는 7.0/7.5/10.2ms다. Lv2 전체 micro-F1 0.060333→0.748649는 시계 변경 후의 비교이며 모델이 새로 학습되어 향상된 수치가 아니다.',
        '개화 처음7초는 세 레벨 원음이 상관1.000000으로 동일하다. 0~2.4초 RMS .3543, 2.4~7초 .1786에서 7~11.5초 .000701로 급감한다. 첫16마디 중 정답에 타격이 있는 마디도 1개뿐이다. 이 신호 근거와 11.64초 부근의 독립 상관 최대는 별도 도입 클립과 조용한 본곡 도입부를 지지하며, 정답 시계가 여섯 마디 틀렸다는 해석은 지지하지 않는다. 정확한 영상 편집 의도는 미검증이다. 정답 음표를 추가하거나 삭제하지 않았다.',
        'Shut down·청록은 +11~14ms로 반16분 칸 미만이라 유지했다. 피차일반 세 레벨은 모두 +44ms 최대지만 반 칸44.642857ms 미만이라 기존6.825초를 유지했다. 경계에 가깝다는 불확실성을 기록하며 규칙을 바꿔 적용하지 않았다. 검색 끝점 최대는 없었다.','',
        '## 보정 후 고정 3구성 비교','',
        '세부 악기 전체 micro-F1. O=원본(ROUND-03 후처리 포함), F=미세조정 단독(ROUND-04 고정 후처리), C=ROUND-05 고정 결합(real_songs). 가중치만의 비교가 아니다. 저장 raw 이벤트를 같은 보정 정답으로 채점했으며 곡 재추론·재선택 없음.','',
        '| 곡·레벨 | O | F | C | ROUND-05 C |','|---|---:|---:|---:|---:|']
    for r in rows:
        name=f'{r["song"]} Lv{r["level"]}'+(' **시계 보정 후 재측정**' if r['song']=='pichailban' else '')
        lines.append('| '+name+' | '+' | '.join(f(r[m]['metrics']['all_micro']['f1']) for m in ('original','finetuned','final'))+' | '+f(r['before_round05']['final']['all_micro']['f1'])+' |')
    lines += ['',
        '피차일반의 O/F/C 세 값은 ROUND-05 각각의 값과 동일하다. 그 숫자로 설정이나 체크포인트를 다시 고르지 않았다. 각 곡 전 레벨·악기별·일반/필인·원시 TP/FP/FN은 [보정 후 전체 지표](../../verification/round-06-corrected-real.json)에 보존했다. 아래는 곡별 레벨을 TP/FP/FN으로 합친 악기군 F1이며, 순서는 O / F / C다.','',
        '| 곡 | 킥 | 스네어 | 햇 묶음 | 크래시 | 라이드 | 탐 묶음 |','|---|---|---|---|---|---|---|']
    for r in summary['songs']:
        values=[]
        for name in ('kick','snare','hat','crash','ride','tom'):
            values.append(' / '.join(f(r['configurations'][m]['instruments'][name]['f1']) for m in ('original','finetuned','final')))
        lines.append('| '+r['song']+' | '+' | '.join(values)+' |')
    lines += ['',
        '기본은 original 유지. 확인용 Shut down의 스네어·햇·전체, 청록의 햇, 피차일반의 킥·스네어·전체에 걸린 기존 적용규칙 위반7개는 보정 후에도 그대로다(확인용 시계가 모두 유지됨). 개화의 시계 개선은 조정용 근거이므로 확인용 회귀를 덮어 기본을 변경하지 않는다.','',
        '## 처리 시간','',
        f'같은 조정용 개화 Lv2의 4분 클립, 새 격리 서버8766, decode→분리→두 모델→박자→기보 전체: **{times["wall_seconds"]:.3f}초**(파이프라인 {times["pipeline_seconds"]:.3f}초), ROUND-05 {times["previous_round05_seconds"]:.3f}초보다 {times["difference_seconds"]:.3f}초 느렸다. 2분 이내이나 속도 개선은 달성하지 못했다. 원시 이벤트1110개는 ROUND-05와 완전 일치했다.',
        '미세조정 로딩5.090초·본/겹침7.030초·약한 타격2차13.543초, 원본 로딩.489초·본/겹침52.263초, 전체 채보80.006초다. 두 모델 파형 준비 합계.223초이므로 중복 준비 제거만으로 큰 단축을 기대하기 어렵다. 병목은 원본 디코더이며 이번에는 계측만 추가했다. 배치·정밀도·추론 패스·선택 구성을 바꾸는 최적화는 채택하지 않았다. 단일 측정 차이를 유의한 성능 변화로 주장하지 않는다.','',
        '## 게이트','',
        '| 게이트 | 판정 | 근거 |','|---|---|---|',
        f'| G1 | PASS | 최종 전체{tests["tests"]}/{tests["tests"]}, skip0 |',
        '| G2 | PASS | 실제8766 HTTP health200, 마지막 검증 뒤 검증 서버 종료 |',
        '| G3 | FAIL | micro .839072, 곡별 평균 .833831; 기준 .85 미달 |',
        '| G4 | PASS | micro .818457, 곡별 평균 .826603; 기존 클래스 문턱도 유지 |',
        '| G5 | PASS | 공개28+실제10 악보, 마디 길이 오류0 |',
        '| G6 | PASS | 최종 전체 테스트의 실제모델 drums/band/auto/auto_drums 업로드→MusicXML |',
        '| G7 | FAIL | crash .446281, ride .927757, open_hat .735010, closed_hat .724092, tom .907348 |',
        '| G8 | FAIL | high_tom .429448, mid_tom .434783, floor_tom .732673 |',
        '| R1 | PASS | 3구성×10레벨 전부 ±2% 이내 |',
        '| R2 | FAIL | 결합7/10, 원본4/10; 위 전후표 및 전체 지표 |',
        '| R3 | FAIL | 확인용 킥≥.80/스네어≥.80/햇≥.65, 기존 규약 |',
        '| R6 | FAIL | 피차일반 Lv3 라이드 .483333<.50(n≥30); 다른 항목 전체 JSON |',
        '| I1 | PASS | 실제 업로드·Range·재생선·연주점검·4표기 및 수동 시작 UI |','',
        'R3·R6는 보정 후 세 구성 모두 FAIL이다. n<30 보고만 하는 기존 R6 규약과 ±50ms 공개 매칭·정확한16분 실제 격자 규약을 유지했다. 각 실패 및 표본 수는 [비교·게이트 상세](../../verification/round-06-comparison-summary.json), [최종 게이트](../../verification/round-06-gates.json)에 있다.','',
        '## 독립 리뷰·보호·남은 우려','',
        '이전 세션의 독립 리뷰 보완을 재시험했다. 준비 입력1896개 경로·동결목록·split·stem 해시 검사는 통과하고 누출은 발견하지 않았다. 학습 진입 검증·prepared 해시 재개 대조·모델 내용 기반 캐시·평가의 기본 자동변경 금지가 적용됐다. 과거 학습 시점 prepared 동일성은 소급 증명하지 못한다. 원본/미세조정 stem 네 쌍은 파일 SHA가 다르지만 디코딩 샘플은 완전 동일했다. 학습 재개 비트일치 실패와 같은 데이터 분포에 가까운 공개 평가의 일반화 한계는 해결되지 않았다. 추가 학습 없음.',
        '검사 범위에서 지시서·기존 테스트 기대값·평가세트·매칭·설정·reference·가중치 선택·main·스타일 불변. 사용자 자료·음원·데이터·가중치·체크포인트는 새로 추적하지 않았다. GPU 작업은 직렬, 사용자8000 PID25300 및 health200 유지, 다른 작업트리·시스템 설정·메모리 폴더 수정 없음. [보호 검사](../../verification/round-06-protections.json). UTF-8 strict 디코딩·대체문자 없음·한국어 문구 재독출을 검사했다.','',
        '## 사용자가 써 볼 때 달라진 점·결정 사항','',
        '- 곡 중간 드럼이 쉬어도 뒤 악보가 잘리지 않고 쉼표 마디를 유지한다. 자동 도입부 제외가 추가됐고 틀리면 ‘악보 시작 위치’를 바꿔 재분석 없이 복원·건너뛸 수 있다.',
        '- 원곡/분리 드럼을 듣고 악보 위 재생선을 따라가며 악보 소리를 겹칠 수 있다. 연주 녹음을 올리면 맞음·빠름·늦음·빠진 음·추가 타격과 빠르기 변화를 보여준다.',
        '- 명시된 악센트·플램·32분음표·고스트 괄호를 그린다. 자동 표기 추정 정확도가 검증됐다는 뜻은 아니다.',
        '- 기본 모델을 바꿀지(원본 유지/미세조정/고정 결합), 남은 정확도 FAIL을 수용할지, 조용한 도입부·심벌·탐 및 속도 개선의 다음 우선순위는 사용자가 정한다. 현재 자동 선택·적용 없음.',
        '- 사용자8000은 기존 프로세스 그대로다. 새 기능을 그 서버에 보이는 시점은 Claude와 사용자가 정한 재시작 이후다. iPhone/iPad·마이크·실제 인쇄 수용검사와 가중치 배포 권리 검토도 남는다.','',
        '## 재현·푸시 커밋','',
        '`scripts/round06_browser_smoke.py` 기본 실행은 새 실제 업로드·연주 추론을 수행한다. 마지막 화면 회귀 검사는 ROUND06_REUSE_JOB/ROUND06_REUSE_PRACTICE로 완료 작업을 재사용했다. `round06_geometry --public`은 저장 raw 기보 검사다. `round06_clock`은 고정 해시 overlay 캐시만 재사용한다. `round06_compare`는 이미 완료한 후속 측정을 재실행하지 않으며 결과 JSON을 읽는다. ROUND-05 workflow/confirmation은 다시 실행하지 않았다.','',
        '이전 세션: 9c34b55(진행), 1c747d5(리뷰 보완); 병합 fd3da51·342b11e. 이번 세션 푸시:']
    lines += ['']+['- `'+v+'`' for v in git('log','--reverse','--format=%h %s','1c747d5..HEAD').splitlines()]
    lines += ['','최종 보고·보호 검증 커밋도 같은 브랜치에 추가 푸시한다. PR·main 머지는 하지 않는다.','']
    verified_text(ROOT/'docs/ai/results/ROUND-06.md','\n'.join(lines))
    update('E',f'A→E 완료. 최종{tests["tests"]}/{tests["tests"]}, G5 38곡0오류, I1 헤드리스7+4표기 PASS. G3/G7/G8/R2/R3/R6 FAIL 유지. R2결합7/10·기본원본4/10. C개화+65/+116/+115ms,피차일반유지. 4분90.155초,기본original·8000보존. 상세 결과 ROUND-06.md.',immediate='회차 실행 완료. 자동 정확도 FAIL은 남음; 기본 구성·실패 수용·8000재시작·직접 기기 확인은 사용자 결정.',complete=True)
    # Include the final generated Korean documents in the UTF-8 check too.
    protect()
    print('Final report',tests,gate,flush=True)


if __name__=='__main__':main()
