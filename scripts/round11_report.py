"""Render the ROUND-11 report from saved measurements, without re-importing PDFs."""
import json
import hashlib
from pathlib import Path
import subprocess
from scripts.round11_probe import OUT,BASE,write

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def flag(value):return 'PASS' if value else 'FAIL'
def number(value):return 'N/A' if value is None else f'{value:.6f}'

def main():
    rows=read(OUT/'metrics.json');assert len(rows)==18,'Wait for all eighteen measurements'
    real=read(OUT/'real.json');assert len(real)==2
    browser=read(OUT/'browser/results.json');checks=read(OUT/'checks/results.json')
    frozen=read(OUT/'freeze.json')['sha']
    subprocess.check_call(['git','diff','--exit-code',frozen,'--','backend/app/scores','scripts/round11_measure.py','scripts/round11_browser.py','scripts/round11_checks.py','tests/test_outline_pdf.py'])
    after=(OUT/'freeze.json').stat().st_mtime
    evidence=[OUT/'metrics.json',OUT/'real.json',OUT/'checks/results.json',OUT/'browser/results.json',
              *(OUT/'corpus'/r['song']/f'lv{r["level"]}.outline.json' for r in rows)]
    assert all(p.stat().st_mtime>=after for p in evidence),'Stale measurement evidence'
    write(OUT/'provenance.json',dict(frozen_sha=frozen,runtime_diff_empty=True,all_evidence_newer_than_freeze=True,evidence=[str(p) for p in evidence]))
    cid_maps=read(OUT/'cid-maps.json');assert set(cid_maps)=={'/Identity'}
    real_integrity=[]
    for r in real:
        score=read(OUT/'real'/Path(r['file']).stem/'score.json')
        ui=next(b for b in browser['rows'] if b['file']==r['file'])
        ui_score=read(OUT/'browser/api/scores'/ui['score_id']/'revision-1/score.json')
        assert score==ui_score,'UI and direct measurement imported different scores'
        assert all(b['review'] for b in score['bars'] if not b['duration_valid'])
        before=OUT/'browser/api/scores'/ui['score_id']/'source.pdf'
        after=BASE/r['file']
        source_sha=hashlib.sha256(after.read_bytes()).hexdigest()
        assert source_sha==hashlib.sha256(before.read_bytes()).hexdigest()
        real_integrity.append(dict(file=r['file'],sha256=source_sha,uploaded_copy_matches_final_original=True))
    write(OUT/'real-source-integrity.json',real_integrity)
    unchanged=sum(r['text_hash_unchanged'] for r in rows)
    o1=sum(r['O1'] for r in rows);o2=all(r['O2'] for r in real);o3=all(r['O3'] for r in browser['rows']) and not browser['exceptions']
    g1=unchanged==18 and checks['pytest_returncode']==0 and all(r['returncode']==0 for r in checks['nodes'])
    source='docs/ai/instructions/ROUND-11.md'
    old=subprocess.check_output(['git','rev-parse','b2004e9:'+source],text=True).strip()
    now=subprocess.check_output(['git','hash-object',source],text=True).strip();assert old==now
    lines=['# ROUND-11 결과','',
      f'코드 고정: `{frozen}`. 인식 구현 `4de0cb7`, 동일 도형 병합 최적화와 일반 글자/하이햇 표기 보완을 포함한다. 모든 측정은 CPU와 이 작업트리에서 실행했다. PR·머지·8000 서버 변경은 하지 않았다. **O1/O2/G1 미달을 수용하거나 정확도를 승인한 결과가 아니다.**','',
      '## 게이트','',
      '| 게이트 | 판정 | 측정·제한 |','|---|---|---|',
      f'| G1 | {flag(g1)} | 글자 결과 SHA256 {unchanged}/18 동일. 전체 pytest {checks["tests"]-checks["failures"]-checks["errors"]}/{checks["tests"]} 통과, {checks["failures"]} 실패, {checks["errors"]} 오류, {checks["skipped"]} 건너뜀. Node 4종 통과. |',
      f'| O1 | {flag(all(r["O1"] for r in rows))} | {o1} PASS / {sum(bool(r.get("text")) and not r["O1"] for r in rows)} FAIL / {sum(not bool(r.get("text")) for r in rows)} 미검증. 글자 대비 구조 {sum(r.get("P1_vs_text",False) for r in rows)}/18 동일. 정답 없는 추가 2레벨은 P2 미검증이며 통과로 세지 않음. 하마 전체 템포 P1 누락 포함. |',
      f'| O2 | {flag(o2)} | 두 파일 모두 오류 없이 읽었지만 각각 길이 일치 95% 미달. |',
      f'| O3 | {flag(o3)} | 실제 서버 8900 + headless CDP 8901. 자작 1개·실제 2개 업로드/대조/확정/기준 등록/연주 화면 열기. 393px, 한글 제목 포함. JS 예외 {len(browser["exceptions"])}개. |','',
      '## A. 정답 있는 윤곽선 시험 자료','',
      '지시서 A의 열거는 16개이고 게이트는 18개다. Shut down·청록 Lv3을 추가해 6곡×3레벨을 모두 사용했다. 이 두 추가 레벨의 정답 JSON은 없어 원본 글자 결과와의 직접 격자 일치를 별도로 측정한다. 자료를 점수에 맞춰 제외하거나 새 정답을 만들지 않았다. 이전 ROUND-08에서 노출된 자료를 재사용한 회귀 측정이며 새로운 독립 확인용 검증은 아니다.','',
      '`scripts/round11_convert.py`는 pdfminer의 실제 글자 행렬·CID·글자 간격을 따라 내장 TrueType의 동일 글리프를 fontTools BasePen으로 경로화한다. 이차 곡선은 삼차 곡선으로 바꾸고, 각 삼차 곡선을 t=.5에서 이분한 뒤 0.0075pt로 양자화하며 even-odd로 채운다. 원래 선/빔의 좌표를 유지하고 장식 이미지는 제외한다. 결과 PDF·원본 가져오기 JSON·최초 기준 해시는 `var/qa/round11/corpus/`, `baseline.json`에만 있다. Git에는 자작 PDF 생성 코드만 넣었다.','',
      f'원본의 페이지별 CID 글꼴 리소스 {sum(cid_maps.values())}개가 모두 Identity CID→GID 매핑임을 별도 확인했다(`cid-maps.json`). 최종 인식/평가 코드의 고정 커밋 대비 diff가 없고 모든 최종 증거 파일이 동결 기록 이후 생성됐음을 `provenance.json`에서 대조한다.','',
      '| 자료 | 파일 수 | 문자 | 글꼴 | 이미지 | 곡선 수 범위 | 삼차 명령 수 범위 |','|---|---|---|---|---|---|---|']
    inv=[r['inventory'] for r in rows]
    lines.append(f'| 변환 시험 PDF | {len(inv)} | {sum(r["chars"] for r in inv)} | {sum(r["fonts"] for r in inv)} | {sum(r["images"] for r in inv)} | {min(r["curves"] for r in inv)}~{max(r["curves"] for r in inv)} | {min(r["cubics"] for r in inv)}~{max(r["cubics"] for r in inv)} |')
    for r in real:
        i=r['inventory'];lines.append(f'| {r["file"]} | 1 ({i["pages"]}쪽) | {i["chars"]} | {i["fonts"]} | {i["images"]} | {i["curves"]} | {i["cubics"]} |')
    lines += ['',
      '문자/폰트/이미지가 없는 성질은 같다. Microsoft 파일은 곡선 분할·양자화뿐 아니라 오선이 한 시스템 전체에 걸쳐 있고, 기둥과 음표가 한 경로인 경우·성부가 나뉜 경우·글꼴 모양 차이가 있다. 인쇄 전 글꼴 이름은 없어 MScore와 동일한 글꼴이라고 확인하지 못했다. 시험 PDF의 이분/양자화/even-odd 변형은 실제 출력의 모든 GDI 변형을 재현한 것이 아니며, 이 차이는 O2 실패와 함께 남긴다.','',
      '## B. 인식과 연결','',
      '`backend/app/scores/outline.py`만 새 인식 코드를 가진다. 문자 0인 페이지에서만 실행하며 기존 글자 페이지는 그대로 통과한다. `importer.py`는 페이지 어댑터·확인 필요 목록·방법 표시의 최소 연결만 추가했다. API와 UI 코드는 변경하지 않았다.','',
      'OFL Bravura·BravuraText·Edwin·Tinos 4스타일의 필요한 음악/ASCII 글리프를 사전으로 쓴다. 경로를 이동/크기 정규화하고, 윤곽 수·경계 상자 비율·호 길이에 따른 표본의 양방향 최근접 경계 거리를 비교한다. 오차 = 평균 경계 거리 + .12×로그 비율 차이, 허용 상한 .075. .04보다 큰 대응은 제안 코드/오차/좌표를 확인 필요에 남긴다. 이 값은 확률적 신뢰도가 아니다. 곡선 분할·시작점·진행 방향에 덜 민감하며 글꼴 경로 이외 학습이나 영상 인식은 없다.','',
      '바깥 윤곽과 구멍이 여러 그리기 명령인 경우 포함 관계로 합친다. 여러 글자가 합쳐진 경로는 바깥 윤곽별로 나누어 전부 인식되는 경우만 채택하고 부분 성공을 확정하지 않는다. 분리된 비포함 획의 일반적인 재조합은 미완료라 확인 대상으로 남는다. 기둥 연결로 제목/마디 숫자의 음표 오인을 줄이고, 오선 위치로 긴 쉼표·점/반복 점·개폐 표시를 구분한다. 레거시 다이아몬드는 자체 면적/볼록성 규칙으로 읽고 확인 표시를 남긴다.','',
      '숫자·박자표·템포·잇단 숫자를 기존 chars/symbols 좌표로 복원한다. 메트로놈 음표 또는 두 획의 명시적인 `=`와 숫자를 읽어 BPM을 얻는다. 오선/마디선/빔/기둥은 기존 해석기를 사용한다. Microsoft 오선 간격 반올림과 전체 시스템 마디선만 어댑터 안에서 복원한다. 모르는 채움 경로는 좌표를 보존해 해당 마디의 확인 필요에 넣는다. 한글 제목 복원은 하지 않는다.','',
      '일반 글자는 잉크 경계 대신 폰트 em 상자로 복원해 대/소문자의 줄 순서가 바뀌지 않게 했다. 인접 H 두 글자와 같은 기준선의 Open/Close 단어가 있을 때만 H.H 표기의 쉼표/점과 간격을 복원한다. 큰 오류의 원인이었던 열린 하이햇 상태 누락을 고친 일반 표기 규칙이며 파일명/정답/곡별 규칙은 사용하지 않는다. 자체 생성한 4마디에서 열기→다음 마디 유지→닫기→다음 마디 유지도 검사한다.','',
      '## C. 레벨별 O1','',
      'P2는 기존 `evaluation.real.grids/set_score`의 정확 위치·악기별 micro-F1, 기존 제외 규칙을 그대로 사용한다. v2가 있으면 v2를 쓰며 원본 정답 SHA256을 전후 대조한다. 자동 결과로만 판정하고 질문 답변으로 대체하지 않는다. `|윤곽 F1−글자 F1| ≤ .005`를 적용한다. P1은 BPM/박자/마디 수 외에 정답의 전체 마디 BPM·박자도 확인한다. 하마 37마디 템포 누락은 두 경로 모두 실패다. 글자 자체의 낮은 정확도가 O1에서 개선되었다고 주장하지 않는다.','',
      '| 곡·레벨 | 글자 F1 | 윤곽 F1 | 차이 | P1 글자/윤곽 | 글자↔윤곽 직접 격자 F1 | O1 |','|---|---|---|---|---|---|---|']
    for r in rows:
        t=r.get('text',{});o=r.get('outline',{})
        p1=f'{flag(t["P1"])}/{flag(o["P1"])}' if t else 'N/A'
        lines.append(f'| {r["song"]} Lv{r["level"]} | {number(t.get("P2",{}).get("f1"))} | {number(o.get("P2",{}).get("f1"))} | {number(r.get("delta"))} | {p1} | {number(r.get("agreement",{}).get("f1"))} | {flag(r["O1"]) if t else "미검증"} |')
    lines += ['',
      '직접 격자 F1은 정답과 비교한 P2가 아니다. P2 숫자가 비슷해도 서로 다른 음표의 오류가 상쇄될 수 있으므로 직접 일치도도 함께 보고한다. 레벨별 악기별 세부 수치, P1 구성 요소, 입력/정답 해시, 도형 통계와 초 단위 처리 시간은 `var/qa/round11/metrics.json`에 있다. 중간 실패 수치는 `initial-metrics.json`, `intermediate-metrics.json`, `frozen-slow-metrics.json`, `af51efa-metrics.json`, `b9d6732-metrics.json`에 보존한다.','',
      '## 실제 너를 보내고 두 파일','',
      '정답 파일이 없으므로 정확도/F1은 계산하지 않는다. BPM 64는 원본 헤더의 `♩ = 64`와 시각 대조했으며, 120 기본값을 실제 읽은 BPM으로 보고하지 않았다. 아래 길이 비율은 가져온 **펼친 마디 기준**의 기존 `duration_valid` 통계다. 독립적인 음악 정확도 수치가 아니다.','',
      '| 파일 | BPM | 쓴 마디/펼친 마디 | 길이 일치 | 비율 | 확인 필요 | O2 |','|---|---|---|---|---|---|---|']
    for r in real:
        lines.append(f'| {r["file"]} | {r.get("bpm","N/A")} | {r.get("written","N/A")}/{r.get("measures","N/A")} | {r.get("duration_valid","N/A")} | {r.get("ratio",0):.2%} | {r.get("review_bars","N/A")} | {flag(r["O2"])} |')
    lines += ['',
      '고정 seed=11로 실제로 쓴 마디 번호에서 파일별 4개를 무작위 추출했다. 웹 대조 화면의 PDF 영역과 OSMD 한 마디를 나란히 캡처했다. 이미지·원본 사본·가져온 악보는 모두 `var/`에만 있으며 사용자 자료를 Git에 넣지 않았다.','']
    for r in browser['rows'][1:]:
        lines.append(f'- {r["file"]}: '+', '.join(f'{s["source_measure"]}마디 ({s["image"]})' for s in r.get('samples',[])))
    lines += ['',
      '표본 그림에서는 X 음표/꼬리 누락과 손·발 동시 성부를 한 리듬 커서로 합치는 오류가 보인다. 일부 잘못 읽은 도형의 기둥/빔 연결도 남았다. 길이 미달은 전부 확인 필요로 남기며 자동 기준 악보로 정확하다고 수용하지 않는다.','',
      '## O3와 기존 테스트','',
      '`python -m scripts.round11_browser`는 기존 scripts/의 headless CDP 방식을 사용한다. 기존 프로세스를 종료하지 않고 포트 점유 시 실패하며, 자체 프로필/서버만 종료한다. 실제 2개와 자작 1개에 대해 multipart 업로드→동일 마디 PDF/OSMD→확정→`/api/practice-scores`의 PDF 악보 등록→연주 점검 기준 열기를 확인했다. 너비 393px에서 세로 배치·가로 넘침 없음, 한글 파일명도 확인했다. 실제 2개의 UI 저장 악보와 직접 측정 악보가 완전히 같고, 길이 불일치 마디가 전부 확인 필요에 들어 있음을 대조했다. 결과/스크린샷은 `var/qa/round11/browser/`. 실제 아이폰·마이크·오디오 추론의 수용 시험은 이번 O3에 포함하지 않는다.','',
      f'전체 pytest의 8개 실패는 이 새 작업트리에 없는 고정 E-GMD 오디오/MIDI, band_synthetic_fix_a 오디오, 기존 평가 MusicXML 때문이다. 데이터 무결성 2·실제 E2E 4·MIDI 매핑 1·전체 평가 악보 1개다. 새 윤곽 테스트 4개와 기존 PDF 테스트 10개는 통과했다. 새 테스트를 포함해 전체 {checks["tests"]}개 중 {checks["tests"]-checks["failures"]-checks["errors"]}개가 통과했으며, 8개를 skip 처리하거나 기대값을 바꾸지 않았다. G1은 FAIL이다. 본 세션은 main의 evaluation 폴더를 읽어 복사하지 않았다(허용된 main 읽기 범위는 var뿐).','',
      '## 패키지·라이선스·보호','',
      '새 패키지 설치 없음. 기존 fontTools 4.68.0(MIT), pdfplumber 0.11.8/pdfminer.six 20251107(MIT), pypdf 6.12.0(BSD), pypdfium2 5.14.0/PDFium(Apache/BSD 및 제3자 고지), NumPy/SciPy(BSD), Pillow(MIT-CMU), headless Chrome/CDP를 썼다. Bravura/BravuraText/Edwin/Tinos 사전과 인접 저작권 고지는 OFL-1.1이다. Git 사전에는 사용자 PDF의 경로/음표/좌표가 들어 있지 않다. 출처·폰트 SHA는 사전의 sources, 원문은 [라이선스 문서](../../licenses.md)에 있다.','',
      '내장 MScore/FreeSerif의 GPLv3+ 글꼴 예외는 사용 전에 보고했고 로컬 PDF 변환에만 사용했다. 내장 Gulim도 로컬 문서 변환에만 사용했다. 해당 폰트/윤곽 사전을 배포하지 않는다. 기존 FFmpeg GPL 빌드도 전체 테스트 전에 보고했고 설치·재배포하지 않았다. PyMuPDF/AGPL 미사용. GPU·Computer Use·시스템 설정 변경 없음.','',
      f'지시서 Git blob SHA `{old}`와 현재 파일 hash-object가 같다. 지시서 디렉터리를 수정하지 않았다. 18개 시험 원본 PDF·정답은 최종 측정 전후 해시를 대조했다. 실제 두 PDF도 먼저 업로드해 둔 사본과 최종 원본의 SHA256이 같다(`real-source-integrity.json`). 원본은 rb/read_text로만 읽었다. 모든 쓰기는 지정 작업트리와 var에 한정했다. 다른 작업트리와 사용자 8000 서버의 파일·git 상태·프로세스를 변경하지 않았다.','',
      '## 푸시·재현·남은 작업','',
      '- `b2004e9`: 지시서 원문 첫 커밋/브랜치 푸시.','- `9ea26d7`: 변환기·18레벨 최초 기준/진행 기록.','- `4de0cb7`: 별도 인식 모듈·OFL 사전·테스트·헤드리스 검증.','- `af51efa`: 전체 BPM P1 감사·동일 경로 병합 최적화.','- `b9d6732`: OFL 일반 글자 사전·em 상자·하이햇 개폐 글자 복원.','- `fcad3e0`: 음악 기호와 영문 M/Q 문맥 구분·일반 글자 줄 정렬.','- 이 결과 보고서와 진행 종료 기록은 후속 문서 커밋으로 같은 브랜치에 푸시한다.','',
      '재현(작업 폴더는 `C:\\Project\\drumscribe-outline`, Python은 conda drumscribe):','',
      '```text','python -X utf8 -m scripts.round11_measure','python -X utf8 -m scripts.round11_checks','python -X utf8 -m scripts.round11_browser','python -X utf8 -m scripts.round11_report','```','',
      '최초 기준은 var의 기존 baseline.json을 보존한다. 새 기준을 만들기 위해 덮어쓰지 않는다. 완전히 새 환경의 A는 지시서 첫 커밋 상태에서 `python -m scripts.round11_corpus --baseline`을 실행한다. 파생물은 Git에 없으므로 사용자 로컬 원본/정답이 있어야 전체 측정을 재현할 수 있다.','',
      '남은 작업: 레거시 출력의 기둥과 합쳐진 머리/분리 획·다른 머리 모양, 다성부 리듬, 붙임줄·반복·잇단음과 숫자 오인, 마디별 템포 보존, Shut down·청록 Lv3의 독립 정답 확보, 누락된 기존 테스트 자산 준비. O1 원본 대비 비슷한 F1만으로 음표가 동일하다고 단정할 수 없다. O2 95%를 넘기기 전에는 실제 두 파일의 자동 판독 정확도 완료로 간주하지 않는다. ROUND-10과의 합치기·main 병합은 하지 않았다.','']
    path=Path('docs/ai/results/ROUND-11.md');path.parent.mkdir(parents=True,exist_ok=True);path.write_text('\n'.join(lines),encoding='utf-8')
    assert '\ufffd' not in path.read_text(encoding='utf-8') and '윤곽선' in path.read_text(encoding='utf-8')
    print(dict(G1=g1,O1=all(r['O1'] for r in rows),O1_pass=o1,O2=o2,O3=o3,text_hashes=unchanged),flush=True)

if __name__=='__main__':main()
