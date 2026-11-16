"""Write measured FIX-C results without changing any evaluation gates."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app import runtime
from backend.app.pipeline.transcribe import PREPROCESSING
from evaluation.cache import cache_directory
from evaluation.velocity import recall_bands, BANDS


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    frozen = load(ROOT/'docs/verification/fix-c-freeze.json')
    commands = load(ROOT/'docs/verification/fix-c-commands.json')
    checks = {r['check']: r for r in commands['checks']}
    assert len(checks) == 8
    after = {name: load(ROOT/f'evaluation/results/{name}.json') for name in ('drums_only','band_mix')}
    bands = {}
    review_b_report = load(ROOT/'evaluation/results/review-b.json')
    for name, report in after.items():
        manifest = load(ROOT/f'evaluation/datasets/{name}.json')
        bins = {version: {f'{lo}~{hi}': {'reference':0, 'tp':0} for lo,hi in BANDS} for version in ('before','after')}
        exact_review_b = 0
        for track in manifest['tracks']:
            reference = load(ROOT/track['reference'])
            for version in bins:
                folder = (runtime.VAR/'evaluation'/manifest['cache_set']) if version == 'before' else cache_directory(manifest,name)
                prediction = load(folder/(track['id']+'.json'))
                if version == 'after':
                    assert prediction['preprocessing'] == PREPROCESSING
                    assert prediction['audio_sha256'] == track['audio_sha256']
                    review_b = load(runtime.VAR/'review-b/peak08'/name/(track['id']+'.json'))
                    comparable = lambda events: sorted((e['onset'],e['model_pitch'],e['velocity']) for e in events)
                    exact_review_b += comparable(prediction['events']) == comparable(review_b['events'])
                result = recall_bands(reference, prediction['events'])
                for band, counts in result.items():
                    for key in counts:
                        bins[version][band][key] += counts[key]
        for version in bins:
            for c in bins[version].values():
                c['recall'] = c['tp']/c['reference'] if c['reference'] else 0.
        for index, (lo, hi) in enumerate(BANDS):
            assert bins['before'][f'{lo}~{hi}'] == review_b_report['diagnostics'][name]['recall_bins'][f'velocity_{index}']
        bands[name] = {**bins, 'exact_raw_event_tracks_vs_review_b_peak08':exact_review_b}
        assert report['preprocessing'] == PREPROCESSING
        assert report['tolerance_seconds'] == .05 and not report['quantized']
        assert report['manifest_sha256'] == frozen['protected_sha256'][f'evaluation/datasets/{name}.json']
    suite = {}
    for gate in ('G1','G5','G6'):
        text = (ROOT/checks[gate]['log']).read_text(encoding='utf-8')
        matched = re.search(r'(\d+) passed[^\r\n]*',text)
        assert matched and checks[gate]['exit_code'] == 0
        suite[gate] = {'passed':int(matched[1]), 'summary':matched[0]}
    browser = load(ROOT/'docs/verification/fix-c-browser-proof.json')
    proof = {'preprocessing':dict(PREPROCESSING), 'before':frozen['baseline'], 'after':after,
             'velocity_recall':bands, 'velocity_policy':'All reference hits, full-set detailed-class chronological one-to-one +/-50ms matching, then bin by reference velocity. Same grouping as REVIEW-B; no per-bin rematching or exclusion.',
             'tests':suite, 'health_http':browser['health_http'],
             'merge':{'design_commit':'91092a1e94ea163d15dd2baeaf23da7ce2651ea5','merge_commit':'41ab599','conflicts':0,
                      'frontend_behavioral_fixes':[], 'frontend_identical_to_design':True},
             'user_acceptance':'G3·G4·G7 미달을 초안으로 수용, 2026-11-16'}
    (ROOT/'docs/verification/fix-c-final.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    drums,band = after['drums_only'],after['band_mix']
    def classes(r):
        return ' / '.join(f'{r["per_class"][c]["f1"]:.6f}' for c in ('kick','snare','hat'))
    detail = ' / '.join(f'{drums["detail"][c]["f1"]:.6f}' for c in ('crash','ride','open_hat','closed_hat','tom'))
    lines = ['## FIX-C', '', '2026-11-16. **G3·G4·G7 미달을 초안으로 수용, 2026-11-16**. 약한 타격을 모두 포함한다. 정확도 개선은 다음 회차의 필수 작업이다. PR은 생성하지 않았고 main 병합도 하지 않았다.', '',
        '| 게이트 | 최종 판정 | 최종 수치·증거 |', '|---|---|---|',
        f'| G1 | PASS | {suite["G1"]["summary"]} |',
        f'| G2 | PASS | 실서버 curl /health HTTP {browser["health_http"]} |',
        f'| G3 | {drums["gate"]} | 20곡·5키트, micro-F1 {drums["micro"]["f1"]:.6f}; 킥/스네어/햇 {classes(drums)}; 곡평균 {drums["track_mean_f1"]:.6f} |',
        f'| G4 | {band["gate"]} | 고정 합성 밴드 8곡, micro-F1 {band["micro"]["f1"]:.6f}; 킥/스네어/햇 {classes(band)}; 곡평균 {band["track_mean_f1"]:.6f} |',
        f'| G5 | PASS | 정규화 예측으로 재생성한 28곡의 마디 길이 오류 0건; {suite["G5"]["summary"]} |',
        f'| G6 | PASS | {suite["G6"]["summary"]}; 실제 모델 드럼 WAV·밴드 MP3 2/2 업로드→MusicXML, 보정 후 원시 해시 불변 |',
        f'| G7 | {drums["G7"]} | 크래시/라이드/오픈햇/클로즈햇/탐 F1 {detail}; 각 정답 ≥30 |', '',
        '기준은 G3 0.85/클래스 0.75/곡평균 0.80, G4 0.75/0.65/0.70, G7 각 0.60 그대로다. 양자화 전 원시 onset, 같은 클래스, ±50ms 일대일 매칭과 평가 목록·정답은 불변이다.', '',
        '### 정규화 전후', '',
        '모노 평균 → 모델 24kHz 리샘플 → 전체 클립 절대 peak=1 정규화를 드럼 입력과 Demucs 분리 stem 모두에 기본 적용했다. peak < 1e-5이면 증폭하지 않으며 무음·빈 입력·비유한 값·상대 강약 보존·모델 입력·캐시 격리 회귀를 추가했다. 약한 타격을 제거하거나 구간별 문턱값을 조절하지 않았다.', '',
        '| 평가 세트 | 전 micro-F1 | 후 micro-F1 | 전 곡평균 | 후 곡평균 |', '|---|---:|---:|---:|---:|']
    for name,r in after.items():
        old = frozen['baseline'][name]
        lines.append(f'| {name} | {old["micro"]["f1"]:.6f} | {r["micro"]["f1"]:.6f} | {old["track_mean_f1"]:.6f} | {r["track_mean_f1"]:.6f} |')
    lines += ['', 'REVIEW-B peak08의 원시 예측과 이번 제품 경로 예측을 onset·pitch·velocity로 비교한 완전 일치 곡 수: ' + ', '.join(f'{name} {bands[name]["exact_raw_event_tracks_vs_review_b_peak08"]}/{after[name]["track_count"]}' for name in after) + '.']
    lines += ['', '전처리 전체 설정(정규화 방식·하한·모노·리샘플·버전)과 모델/variant의 SHA256을 캐시 디렉터리 키에 넣고 캐시 내부 설정도 확인한다. 기존 무정규화 캐시는 보존하고 신규 예측을 별도 생성했다. 기보 생성과 전곡 정합성 테스트도 동일 캐시를 참조한다.', '',
              '### 세기 구간별 검출률', '',
              'REVIEW-B와 같은 세부 악기 묶음(라이드 벨→라이드, 탐 묶음)을 사용한다. 전체 정답과 예측을 먼저 일대일 매칭한 뒤 **정답 MIDI velocity**로 나누었다. 모든 악기를 포함한 검출률이며 G3의 3종 recall과 구별한다. 구간마다 재매칭하지 않아 예측을 중복 사용하지 않는다.', '',
              '| 세기 | 드럼 전 TP/정답 (recall) | 드럼 후 TP/정답 (recall) | 밴드 전 TP/정답 (recall) | 밴드 후 TP/정답 (recall) |', '|---|---:|---:|---:|---:|']
    for lo,hi in BANDS:
        key = f'{lo}~{hi}'
        values = [bands[name][version][key] for name,version in [('drums_only','before'),('drums_only','after'),('band_mix','before'),('band_mix','after')]]
        lines.append('| '+key+' | '+' | '.join(f'{x["tp"]}/{x["reference"]} ({x["recall"]:.2%})' for x in values)+' |')
    lines += ['', '정규화 전 구간별 TP·정답·recall은 REVIEW-B JSON과 전부 일치한다. ROADMAP의 "세기 32 미만 검출률 32%" 요약과는 차이가 있다: 실제 0~31은 드럼 3.77%, 32~63이 32.30%였다. ROADMAP은 요청대로 원문을 보존했으며 이 표의 재검증 수치를 기준으로 보고한다.', '',
              '### 세부 악기', '', '| 악기 | 드럼 전 F1 | 드럼 후 F1 | 정답 수 | 밴드 후 F1 (보고용) |', '|---|---:|---:|---:|---:|']
    for c,r in drums['detail'].items():
        lines.append(f'| {c} | {frozen["baseline"]["drums_only"]["detail"][c]["f1"]:.6f} | {r["f1"]:.6f} | {r["reference"]} | {band["detail"][c]["f1"]:.6f} |')
    for c,r in drums['individual_toms'].items():
        lines.append(f'| {c} (보고용) | {frozen["baseline"]["drums_only"]["individual_toms"][c]["f1"]:.6f} | {r["f1"]:.6f} | {r["reference"]} | {band["individual_toms"][c]["f1"]:.6f} |')
    lines += ['', '### 디자인 merge·브라우저 검증', '',
              '- `origin/feat/round-02-design`의 `91092a1`을 merge commit `41ab599`로 통합했다. 충돌 **0건**, 프런트 HTML·CSS·JS는 디자인 커밋과 동일하다. 별도 프런트 동작 수정 **없음**. 기존 API 보안·오류 처리도 유지했다.',
              '- `scripts/browser_smoke.py`의 음원 종류 선택자를 radio로, 상태 문구와 결과 화면 조건을 새 화면에 맞췄다. 기존 14종 기보 fixture·인쇄 CSS·스크롤·JS 예외 검증은 유지하고, 실제 밴드 MP3/양 경로 정규화/보정 revision 검증을 추가했다.',
              '- 첫 브라우저 검증은 고정 8765 포트 충돌로 서버 기동 실패했다. 테스트 하네스만 로컬 가용 포트를 할당하도록 고친 뒤 재실행 PASS. 시스템/다른 프로세스 변경 없음.',
              '- 실제 HTTP 서버와 Chrome에서 고정 세트 첫 ≥10초 드럼 WAV 1곡 및 밴드 MP3 1곡의 업로드→악보 SVG→BPM 98·첫 박 0.25초 보정→인쇄 버튼 호출·인쇄 CSS를 확인했다. 양쪽 보정 revision 1→2, 원시 채보 SHA256 불변. 데스크톱 1280px/모바일 375px 모두 확인, JS 예외 0건.',
              '- [드럼 데스크톱](screens/fix-c-drums-desktop.png), [드럼 375px](screens/fix-c-drums-mobile-375.png), [밴드 데스크톱](screens/fix-c-band-desktop.png), [밴드 375px](screens/fix-c-band-mobile-375.png), [드럼 인쇄 CSS](screens/fix-c-drums-print.png), [밴드 인쇄 CSS](screens/fix-c-band-print.png). PNG 10개를 커밋한다. 인쇄 버튼은 window.print 호출을 계측했으며 실제 프린터 출력은 미검증이다.', '',
              '### 명령·증거·남은 우려', '',
              '- 실행: `python -m evaluation.run --set drums_only`, `--set drums_only --detail`, `--set band_mix`; 각 `python scripts/render_evaluation.py drums_only/band_mix`; `pytest -q`, `pytest -q tests/test_notation.py`, `pytest -q tests/test_e2e.py`; `python scripts/browser_smoke.py`와 실제 `curl.exe /health`. CLI는 전체 정확도 FAIL이면 exit 1을 그대로 유지했다.',
              '- GPU 평가·모델 브라우저 검증·기보용 박자 추적·전체 테스트는 순차 실행했다. [명령·시간](../../verification/fix-c-commands.json), [실제 브라우저 증거](../../verification/fix-c-browser-proof.json), [실모델 E2E](../../verification/fix-c-e2e-proof.json), [최종 수치·정규화 비교](../../verification/fix-c-final.json), [보호 검사](../../verification/fix-c-protections.json).',
              '- `7258809`에서 FIX-C 지시서와 ROADMAP을 변경 없이 먼저 커밋했다. 보호 지시서·ROADMAP·평가 데이터·원본 매칭/게이트 기준·모델 가중치 해시를 재확인했다. 디자인 worktree는 접근·삭제하지 않았다.',
              '- 라이드는 여전히 취약하고 약한 타격 누락도 남는다. 일부 곡은 전체 음량 정규화로 좋아지지 않거나 악화할 수 있다. 세트 평균 개선을 개별 곡 보장으로 해석하지 않는다. 밴드는 승인된 합성 fallback 8곡이며 실제 밴드 일반화는 미확인이다.',
              '- iPhone/iPad Safari 실기기 녹음·업로드·최종 표시, 인증서 신뢰·방화벽, 실제 프린터는 사용자 확인이 남는다. 모델 학습·문턱값 변경·평가곡 재선정은 수행하지 않았다.', '']
    destination = ROOT/'docs/ai/results/ROUND-01.md'
    old = destination.read_text(encoding='utf-8')
    old = old.split('\n## FIX-C\n')[0].rstrip()
    destination.write_text(old+'\n\n'+'\n'.join(lines),encoding='utf-8')
    readme = ROOT/'README.md'
    text = readme.read_text(encoding='utf-8')
    paragraphs = text.split('\n\n')
    index = next(i for i,p in enumerate(paragraphs) if p.startswith(('**ROUND-01-', '**자동 채보는')))
    paragraphs[index] = f'**자동 채보는 연주와 비교해 고쳐 쓰는 초안입니다.** 음량 정규화를 적용한 현재 정확도는 드럼 전용 20곡 micro-F1 **{drums["micro"]["f1"]:.6f}**, 합성 밴드 8곡 **{band["micro"]["f1"]:.6f}**입니다. G3·G4·G7 기준에는 못 미치며, 특히 **라이드와 약한 타격 검출이 약합니다**. 약한 타격도 평가에 포함했습니다. 사용자는 2026-11-16 이 수준을 초안으로 수용했고, 다음 회차에서 정확도를 반드시 개선합니다. [FIX-C 전체 결과](docs/ai/results/ROUND-01.md#fix-c), [평가 프로토콜](evaluation/PROTOCOL.md)을 확인하세요.'
    readme.write_text('\n\n'.join(paragraphs),encoding='utf-8')
    print(json.dumps({'tests':suite,'micro':{n:r['micro']['f1'] for n,r in after.items()},'velocity':bands},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
