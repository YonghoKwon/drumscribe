"""Append the measured FIX-A report; original ROUND-01 narrative stays intact."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app import runtime


root = runtime.ROOT


def read(name):
    return json.loads((root / f'evaluation/results/{name}.json').read_text(encoding='utf-8'))


before = {name: read(name + '_v1_original') for name in ('drums_only', 'band_mix')}
legacy = {name: read(name + '_v1') for name in before}
control = {name: read(name + '_v1_remapped') for name in before}
after = {name: read(name) for name in before}
for name in before:
    for key in ('micro', 'per_class', 'detail', 'individual_toms', 'track_mean_f1', 'thresholds', 'gate', 'G7'):
        assert before[name][key] == legacy[name][key], ('v1 regression', name, key)
    assert after[name]['thresholds'] == before[name]['thresholds']
    assert after[name]['tolerance_seconds'] == .050 and not after[name]['quantized']
commands = json.loads((root / 'docs/verification/fix-a-commands.json').read_text(encoding='utf-8'))
health = json.loads((root / 'docs/verification/fix-a-health.json').read_text(encoding='utf-8'))
assert health['http_status'] == 200
e2e = json.loads((root / 'docs/verification/fix-a-e2e-proof.json').read_text(encoding='utf-8'))
assert all(e2e[mode]['status'] == 'PASS' for mode in ('drums', 'band'))
assert len(commands['checks']) == 10 and commands['checks'][-1]['check'] == 'G1'
test_log = (runtime.VAR / 'logs/fix-a-G1.log').read_bytes().decode('utf-8', errors='replace')
test_match = re.search(r'(\d+) passed in ([\d.]+)s', test_log)
assert test_match, 'Full tests did not pass'
g1_count, g1_seconds = test_match.groups()
now = datetime.now()
lines = [
    '## FIX-A', '',
    f'- 기록: {now:%Y-%m-%d %H:%M:%S} KST, `feat/round-01-pipeline`. FIX-A 1·2·4절과 3절 참고 열만 수행.',
    '- 지시서 원문 선커밋 `ea81ae9` → 43키트 분류 선커밋 `398309c` → 새 manifest·정답·코드 선커밋 `86ba3e4` → 새 세트 추론. 이 세 커밋은 추론 전에 origin에 push했다.',
    '- 정답/곡 선택에 모델 예측을 사용하지 않았다. 모델·tau-0.8·게이트 수치·±50ms·같은 클래스 일대일 매칭은 유지했다. `onsets.total`의 iterable을 tuple로 보존한 수정은 새 참고 집계의 반복 소비 오류를 고친 것으로 매칭 변경이 아니다. 기존 v1 재집계의 모든 게이트·클래스·세부 수치는 원본과 정확히 일치했다.',
    '- `EGMD_PITCH`는 공식 Roland 표의 22개 pitch를 모두 지원한다. 고정 upstream SHA의 ADT 26종은 한 줄씩 대조해 26/26 일치하여 변경하지 않았다. 근거 URL과 대조 표는 [MAPPING.md](../../../backend/app/notation/MAPPING.md)에 기록했다.',
    '- velocity ≥32는 정답만 필터하고 예측 전체를 유지한 참고 집계다. 참고 값으로 PASS/FAIL을 판정하지 않는다. 모든 게이트는 전체 타격 기준이다.', '',
    '### 수정 전후 게이트', '',
    '| 게이트 | 수정 전 | FIX-A 후 (전체 타격) | 근거 |',
    '|---|---|---|---|',
    f'| G1 | PASS, 19 passed | PASS, {g1_count} passed ({g1_seconds}s) | 전체 테스트, 실제 모델 E2E 포함 |',
    '| G2 | PASS, HTTP 200 | PASS, HTTP 200 | FIX-A 후 실제 서버 curl 재확인, fix-a-health.json |',
]
for gate, name in (('G3', 'drums_only'), ('G4', 'band_mix')):
    lines.append(f'| {gate} | {before[name]["gate"]}, micro {before[name]["micro"]["f1"]:.6f} | {after[name]["gate"]}, micro {after[name]["micro"]["f1"]:.6f} | 클래스/평균 조건 포함, 아래 비교표 |')
notation_tracks = notation_measures = 0
for name in after:
    notation = json.loads((root / f'evaluation/results/{name}-notation.json').read_text(encoding='utf-8'))
    notation_tracks += len(notation)
    notation_measures += sum(x['measure_count'] for x in notation)
    assert all(x['duration_errors'] == 0 for x in notation)
lines += [
    f'| G5 | PASS, 28곡/1210마디 오류0 | PASS, {notation_tracks}곡/{notation_measures}마디 오류0 | 새 평가 세트 전체 기보 생성 및 테스트 |',
    '| G6 | PASS, 실모델 2/2 | PASS, 실모델 2/2 | 새 세트 WAV·합성 밴드 MP3 API→MusicXML, 보정 raw hash 보존 |',
    f'| G7 | {before["drums_only"]["G7"]} | {after["drums_only"]["G7"]} | crash/ride/open/closed/tom 각각 F1≥0.60 및 n≥30 |', '',
    '### 같은 음원에서 매핑 수정 효과와 새 세트의 차이', '',
    'v1은 기존 드럼 머신 포함 세트, v1 remapped는 **같은 음원·같은 원시 예측에서 정답만 수정**한 비교군이다. FIX-A는 새로운 연주/키트이므로 매핑 효과와 세트 효과를 분리해서 읽어야 한다. 새 합성 밴드는 Roland→GM 렌더 pitch 변환도 포함하므로 음원 자체가 달라졌다. v1 합성에는 22/26 무음·58의 GM 타악기 오해석 한계가 있고, remapped 비교군은 그 음원을 그대로 둔다.', '',
    '| 세트 / 지표 | 수정 전 v1 | v1 정답 매핑만 수정 | FIX-A 후 전체 타격 | FIX-A 참고 velocity ≥32 |',
    '|---|---:|---:|---:|---:|',
]
for name in after:
    for key, label in (('micro', '3종 micro'), ('track_mean_f1', '곡 평균')):
        values = [r[name][key]['f1'] if key == 'micro' else r[name][key] for r in (before, control, after)]
        info = after[name]['reference_velocity_ge_32']
        extra = info[key]['f1'] if key == 'micro' else info[key]
        lines.append(f'| {name} {label} | ' + ' | '.join(f'{v:.6f}' for v in [*values, extra]) + ' |')
    for key in ('per_class', 'detail', 'individual_toms'):
        for label in after[name][key]:
            values = [r[name][key][label]['f1'] for r in (before, control, after)]
            values.append(after[name]['reference_velocity_ge_32'][key][label]['f1'])
            lines.append(f'| {name} {key} {label} | ' + ' | '.join(f'{v:.6f}' for v in values) + ' |')
lines += ['', '밴드 세부 악기와 탐 3종 개별 값은 보고 전용이다. v1 및 v1 remapped의 velocity ≥32 참고 값도 각 evaluation/results/*_v1*.json/.md에 보존했다.', '',
          '### FIX-A 클래스별 정밀도·재현율과 실패 원인', '',
          '| 세트 | 평가 | 악기 | TP / FP / FN | 정답 n | 정밀도 | 재현율 | F1 | 전체 타격 판정 / 낮은 쪽 |',
          '|---|---|---|---|---:|---:|---:|---:|---|']
for name, report in after.items():
    for key in ('per_class', 'detail'):
        threshold = (.75 if name == 'drums_only' else .65) if key == 'per_class' else .60
        for label, v in report[key].items():
            status = '보고만' if key == 'detail' and name == 'band_mix' else ('PASS' if v['f1'] >= threshold and (key != 'detail' or v['reference'] >= 30) else 'FAIL')
            low = '재현율' if v['recall'] < v['precision'] else '정밀도' if v['precision'] < v['recall'] else '동일'
            lines.append(f'| {name} | {key} | {label} | {v["tp"]} / {v["fp"]} / {v["fn"]} | {v["reference"]} | {v["precision"]:.6f} | {v["recall"]:.6f} | {v["f1"]:.6f} | {status} / {low} |')
lines += ['', '### FIX-A 실패 클래스 혼동표', '',
          '혼동표는 진단 전용이다. 점수와 같은 클래스 일대일 매칭을 먼저 예약한 뒤, 남은 서로 다른 클래스 타격만 같은 ±50ms에서 시간순 일대일로 연결한다. `미검출`은 이 연결도 없는 정답, `정답 없음`은 남은 예측이다. 오분류 연결은 게이트 TP를 늘리지 않는다. 동시 타격에서는 잘못된 음색의 원인을 유일하게 식별할 수 없으므로 이 표는 가능한 혼동 설명이며 인과 판정이 아니다.', '']
for name, report in after.items():
    for key, labels in (('basic', ['kick', 'snare', 'hat']), ('detail', ['crash', 'ride', 'open_hat', 'closed_hat', 'tom'])):
        if name == 'band_mix' and key == 'detail':
            continue  # G7 is gated only for drums.
        columns = [*labels, 'other', 'no_prediction']
        rows = [*labels, 'other', 'no_reference']
        matrix = {row: {col: 0 for col in columns} for row in rows}
        for row, values in report['confusion'][key].items():
            row = row if row in rows else 'other'
            for col, value in values.items():
                col = col if col in columns else 'other'
                matrix[row][col] += value
        lines += [f'**{name} / {key}** (행=정답, 열=예측; other는 나머지 악기 합)', '',
                  '| 정답 \\ 예측 | ' + ' | '.join(columns).replace('no_prediction', '미검출') + ' |',
                  '|---|' + '---:|' * len(columns)]
        for row in rows:
            lines.append('| ' + row.replace('no_reference', '정답 없음') + ' | ' + ' | '.join(str(matrix[row][col]) for col in columns) + ' |')
        lines.append('')
lines += ['### 세트·실행 조건과 정확한 명령', '',
          '- 키트 전체 43개 이름 분류: 어쿠스틱 30 / 전자·불명·가공 13. SHA256(ROUND-01:kit_name) 순 첫5: manifest의 kits 순서. 곡은 기존 SHA256(ROUND-01:audio_filename) 순, 공식 test·4/4·키트당 고유연주4곡. G7 보충 규칙은 그대로이며 이번에는 초기20곡으로 전 대상 n≥30을 확보했다.',
          '- 새 키트: Modern Funk, Acoustic Kit, West Coast (FUNK), Pop-Rock (Studio), Rockin Gate (80s). 각4곡이며 전체20개 고유 연주다. 이름 판정은 실제 음색 실측이 아니며 Custom/Hybrid/Layered 등은 보수적으로 제외했다.',
          '- 밴드: 새 목록에서 10초 이상 첫8개 고유 연주, 기존 공개 반주4개 순환·반복, drum gain1.0/backing0.5, 0.95/max(1,peak), GeneralUser GS 2.0.3 + FluidSynth2.6.2, 프로그램0/8/16, 44100Hz, 지연31 samples 고정 제거. 새 렌더8곡 clipping0. 원 MIDI의 onset·velocity·파일 해시는 보존.',
          '- RTX4070Ti CUDA, ADT_STR1.0.0/tau-0.8 및 htdemucs 기존 고정 SHA/가중치 사용. GPU 평가와 전체 테스트는 한 프로세스씩 순차 실행했다. 원본 v1 비교는 --cache-only로 새 추론을 금지했다.',
          '- 원본 v1 manifest/정답/결과는 보존했고 원본 결과 스냅샷은 *_v1_original.json/.md에 있다. manifest/결과 보존 검증은 CRLF 정규화 후 내용 일치다. 새 frozen JSON은 .gitattributes에서 LF를 고정해 reference SHA가 새 Windows 체크아웃에서도 보존되게 했다.', '',
          '모든 Python 명령의 인터프리터: `C:\\Users\\ho270\\anaconda3\\envs\\drumscribe\\python.exe`. 저장소 루트에서 실행. 준비 순서는 아래와 같고 새 세트 추론은 frozen 커밋·push 이후다.', '',
          '```text', 'git add -- docs/ai/instructions/ROUND-01-FIX-A.md',
          'git commit -m "docs: record unchanged ROUND-01 FIX-A instructions"',
          '# 43개 분류를 398309c로 커밋한 뒤:',
          'python scripts/archive_fix_a.py', 'python scripts/prepare_egmd.py', 'python scripts/prepare_band.py',
          'python -m pytest -q tests/test_mapping.py tests/test_diagnostics.py tests/test_dataset.py --basetemp=var/tmp/pytest-fix-a-preflight',
          '# 7 passed. 새 manifest/정답을 86ba3e4로 커밋·push한 뒤:',
          'python scripts/run_fix_a_checks.py', '```', '',
          'runner가 실제 실행한 하위 명령·종료 코드·벽시계 시간:', '',
          '| 명령 (python 뒤 argv) | 종료 코드 | 소요 초 | 결과 |',
          '|---|---:|---:|---|']
for check in commands['checks']:
    lines.append(f'| `{ " ".join(check["argv"][1:]) }` | {check["exit_code"]} | {check["seconds"]:.6f} | {check.get("decision", "PASS")} |')
lines += ['', '`python -m pytest -q`는 같은 전용 환경의 `pytest -q` 진입점이다. --basetemp는 저장소 안 임시 파일 격리이며 기대값·선택·매칭을 바꾸지 않는다. 정확도 CLI의 종료1은 FAIL이며 오류를 숨긴 성공 반환이 아니다.', '',
          '최초 평가 시 저장된 집계 뒤 마지막 표 출력에서 Windows cp949가 em dash를 인코딩하지 못했다. 해당 시도는 정상 게이트 종료와 구분해 fix-a-first-attempts.json에 기록했다. CLI stdout을 UTF-8로 고친 뒤 `python scripts/run_fix_a_checks.py --evaluations-only`로 평가7개를 캐시 재집계했다. 최종 CLI7개 로그에는 traceback이 없고 종료코드가 실제 판정과 일치한다. 최초 CUDA 추론 시간은 각 JSON에 보존되며 불필요한 모델 재추론·전체 테스트 반복은 하지 않았다.', '',
          '새 집계의 정확한 TP/FP/FN·모델 처리시간·오디오 길이:', '',
          '| 세트 | TP | FP | FN | 오디오 합(s) | 채보 합(s) | 분리 합(s) |',
          '|---|---:|---:|---:|---:|---:|---:|']
for name, report in after.items():
    v = report['micro']
    lines.append(f'| {name} | {v["tp"]} | {v["fp"]} | {v["fn"]} | {sum(t["duration"] for t in report["tracks"]):.6f} | {sum(t["elapsed_seconds"] for t in report["tracks"]):.6f} | {sum(t["separation_seconds"] for t in report["tracks"]):.6f} |')
lines += ['', '증거: [freeze](../../verification/fix-a-freeze.json), [명령](../../verification/fix-a-commands.json), [실제 E2E](../../verification/fix-a-e2e-proof.json), [실제 health](../../verification/fix-a-health.json). 전체 원시 혼동표·참고 집계·곡별 결과는 evaluation/results/*.json. 음원·MIDI·가중치·원시 예측 캐시는 Git 제외다.', '',
          '### 보호 규칙·사용자 결정·남은 항목', '',
          '- 두 지시서는 원문 그대로이고 SHA256은 ROUND-01 `E767D8B356B8661244C85F04C4ED18FA17E76D209202F5E5A2E34CA74E5C034A`, FIX-A `14C3343757EE999DE708F958B367AE6D7454F0ED6E5EF8FD4406C41B1CC058E5`로 유지했다. docs/ai/instructions/ 아래 수정 없음.',
          '- 시스템 설정·다른 C:\\Project 폴더·기존 conda 환경·전역 패키지 변경 없음. 저장소 외부 쓰기 없음. 비밀정보·음원·MIDI·가중치 커밋 없음. PR 생성·병합 없음.',
          '- **사용자 결정:** 3절 약한 타격을 앞으로 게이트 정답에서 제외할지 여부는 미결정이다. 이번에는 velocity ≥32 참고 열만 구현했고 전체 타격 게이트를 그대로 유지했다. 수정 후 G3/G4/G7 미달을 현재 초안으로 수용할지, 후속 개선을 요청할지도 사용자 결정이다.',
          '- 기존 남은 확인: iPhone/iPad Safari 실기기 업로드·녹음·인쇄, 방화벽·인증서 신뢰 설정은 사용자가 직접 수행한다. 7단계 별도 세션 리뷰는 이번 범위 밖이다.', '']
# Include the live health commands verbatim, in addition to structured evidence.
health_commands = ['실제 G2 재확인 명령(서버는 확인 뒤 종료):', '', '```text',
                   'python -m backend.app --host 127.0.0.1 --port 8765',
                   'curl.exe -sS -o var/qa/fix-a-health.json -w %{http_code} http://127.0.0.1:8765/health',
                   '```', '', '실측 HTTP 200, curl 종료0.', '',
                   '마지막으로 `python scripts/restore_egmd.py --help`(종료0), `python scripts/prepare_band.py`(종료0)를 실행했다. 새 합성8곡은 재생성 후 frozen manifest 및 모든 오디오 SHA256과 일치했다. 보호 지시서 해시·변경하지 않은 매칭 함수 AST·새 자산 해시·혼동표 대각선 TP·Python 구문·금지 아티팩트/비밀 패턴을 검사해 모두 통과했다. [최종 검사 증거](../../verification/fix-a-final-checks.json), [최초 출력 오류 구분](../../verification/fix-a-first-attempts.json)을 보존했다.', '']
insertion = lines.index('### 보호 규칙·사용자 결정·남은 항목')
lines[insertion:insertion] = health_commands
target = root / 'docs/ai/results/ROUND-01.md'
existing = target.read_text(encoding='utf-8')
if '\n## FIX-A\n' in existing:
    existing = existing.split('\n## FIX-A\n', 1)[0].rstrip() + '\n'
target.write_text(existing.rstrip() + '\n\n' + '\n'.join(lines), encoding='utf-8')
print('FIX-A appended;', g1_count, 'tests;', notation_tracks, 'tracks;', notation_measures, 'measures', flush=True)
