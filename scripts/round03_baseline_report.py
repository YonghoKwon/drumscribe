"""Publish numerical aggregates only; references and derivatives remain local."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluation.real import read,write

root=Path('var/real/cheongrok')
data=read(root/'baseline-metrics.json')
assert len(data)==2
report=dict(base='2fe58a5',reference_freeze=read('docs/verification/round-03-reference-freeze.json'),
            upload_identification=read(root/'upload-identification.json'),levels=data,
            policy='Unseen-song baseline before any ROUND-03 product change. Same exact grid rules and frozen all88 bars; no exclusions. Lv1 tuning/Lv2 confirmation from C onward.')
write('docs/verification/round-03-baseline.json',report)
lines=['즉시 보고: 청록 처음 보는 곡 기준선 측정 완료. 기존 G3/G4/G7/G8 미달은 유지하며, 설정 선택은 선택용/Lv1만 사용한다.', '',
       '# ROUND-03 실행 결과', '', '## 처음 보는 곡 기준선 (A→B)', '',
       '- 시작 main `2fe58a5`, 브랜치 `feat/round-03-accuracy`. 지시서 원문 첫 커밋 `64c90fc`, 정답 사전 고정 `f798614`. PR·merge 없음.',
       '- 청록 Lv1·Lv2 각각 88마디 전체와 모든 필인을 모델 출력 전에 고정했다. 103 BPM, 4/4, 반복 없음. 정답/영상/파생물은 `var/real/cheongrok/` 전용이다.',
       '- 사용자 작업 `ef3d5bed65cf4748ac738ac68a51c547`은 Lv1과 일치: 동일217.570975초, 음원 상관0.9999966/RMSE0.000530; Lv2 상관0.309893/RMSE0.254728. 샘플레이트44100/샘플9594880 동일.',
       '- B는 제품 코드·설정을 main과 diff0으로 유지한 새 기본auto 실행이다. 분리 전 입력도 동일 모델/설정으로 별도 추론했다. GPU는 순차 실행, 사용자8000 PID36972 보존.',
       '- 아래 모든 수치는 ROUND-02에서 보지 않은 청록의 처음 보는 곡 기준선이다. B를 본 뒤 정답/마디/필인/매칭을 수정하지 않는다.', '',
       '| 레벨 | BPM(오차%) | 마디(차이) | 첫 강박 오차(s) | 킥/스네어/햇 F1 | 세부 전체/필인 F1 |', '|---|---|---|---|---|---|']
for row in data:
    m=row['grid_f1']
    lines.append(f"| Lv{row['level']} | {row['tempo']:.6f} ({row['tempo_error_percent']:+.6f}%) | {row['measure_count']} ({row['measure_delta']:+d}) | {row['first_downbeat_error_seconds']:.6f} | "+'/'.join(f"{m[k]['f1']:.6f}" for k in ('kick','snare','hat'))+f" | {row['all_micro']['f1']:.6f}/{row['partitions']['fill']['micro']['f1']:.6f} |")
lines+=['', '| 악기 | Lv1 F1(n) | Lv2 F1(n) |', '|---|---|---|']
for k in data[0]['grid_f1']:
    cells=[]
    for row in data:
        m=row['grid_f1'][k];cells.append(('N/A' if m['f1'] is None else f"{m['f1']:.6f}")+f" ({m['reference']})")
    lines.append('| '+k+' | '+' | '.join(cells)+' |')
lines+=['','## B 오류 분해', '',
        '정확한 (마디,16분칸,악기) 일치를 먼저 확보한 뒤, 같은 칸 잔여의 다른 악기를 연결하고, 같은 악기의 ±1칸 잔여를 연결한다. 동시타격 잔여의 오분류 연결은 진단용이며 인과관계 확정이 아니다. F1에는 이런 연결을 정답으로 인정하지 않는다.', '',
        '| 입력·레벨 | 구분 | 정확TP | 미검출 | 오검출 | 오분류 | 한 칸 밀림 | 전체FN/FP |', '|---|---|---:|---:|---:|---:|---:|---|']
for row in data:
    for source,obj in [('분리후',row),('분리전',row['unseparated'])]:
        for partition in ('ordinary','fill'):
            x=obj['partitions'][partition]['errors']
            lines.append(f"| {source} Lv{row['level']} | {partition} | {x['exact_tp']} | {x['missed']} | {x['false_positive']} | {x['misclassified']} | {x['one_tick_shift']} | {x['raw_fn']}/{x['raw_fp']} |")
lines+=['', '전체 오분류 방향과 각 클래스 TP/FP/FN은 [수치 원본](../../verification/round-03-baseline.json)에 기록했다. 약한 타격도 제외하지 않았다. 실제 악보에는 velocity 정답이 없으므로 세기별 측정은 고정 MIDI 평가 세트에서 별도로 보고한다.', '',
        '## C·D', '', '진행 중. 최종 선택·게이트·미세조정 권고는 검증 후 이 절에 기록한다.', '']
Path('docs/ai/results/ROUND-03.md').write_text('\n'.join(lines),encoding='utf-8')
print('Baseline report saved')
