"""Snapshot honest in-progress evidence without opening frozen evaluation data."""
import argparse
import json
import subprocess
from datetime import datetime
from training.common import ROOT, DATA, CONFIG, read, write, digest
from training.progress import update
from training.resume_check import rows


def main(end_session=False):
    process=read(ROOT/'var/logs/finetune/round04-process.json')
    checkpoint=read(ROOT/'var/models/finetune/run/last.json')
    latest=max(rows(process['log']).values(),key=lambda v:v['step'])
    current=read(ROOT/'var/logs/finetune/status.json')
    data=read(ROOT/'docs/verification/round-04-data.json')
    replay=read(ROOT/'docs/verification/round-04-resume.json')
    pairs=read(DATA/'downloads/pairs.json')
    smoke=read(ROOT/'docs/verification/round-04-smoke.json')
    cfg=read(CONFIG)
    health=read(ROOT/'docs/verification/round-04-health.json')
    max_delta=max(abs(v['after']-v['before']) for v in replay['mismatches'].values())
    windows=[v['dedicated_bytes'] for v in checkpoint['windows_vram_samples'] if v.get('dedicated_bytes') is not None]
    commits=subprocess.check_output(['git','log','--reverse','--format=%h %s','6368efc..HEAD'],text=True).strip()
    if end_session:
        write(ROOT/'var/logs/finetune/session-handoff.json',dict(session_ended=True,time=datetime.now().isoformat(),
              process=process,remaining='B training continues. C internal-only policy comparison then committed selection barrier, final evaluation once, product/gate/repro checks/report remain.'))
    snapshot=dict(time=datetime.now().isoformat(),training_process=process,latest_log=latest,checkpoint=checkpoint,
                  source=data['stats'],smoke=smoke['smoke'],training_windows_vram_max_sample=max(windows),
                  stem_pairs=pairs,resume_exact_replay=replay,session_ended_training_continues=end_session,
                  frozen_evaluation_run=False,real_songs_run=False,default_model='original',config_sha256=digest(CONFIG),
                  manifest_sha256=digest(ROOT/'training/manifest.json'),evaluation_performance_overlap=0,user_material_used=False)
    write(ROOT/'docs/verification/round-04-handoff.json',snapshot)
    lines=[
      '# ROUND-04 진행 결과 / 다음 세션 인계','',
      f'기록 {datetime.now():%Y-%m-%d %H:%M} KST. **A 완료, B 학습 진행 중, C 미실행.** '+
       ('현재 Codex 세션은 종료하지만 분리된 학습 프로세스는 계속 실행한다.' if end_session else '분리된 학습 프로세스 실행 중.'),'',
      f'- 브랜치 `feat/round-04-finetune`, 기준 main `6368efc`. 지시문 원본 첫 커밋 `7e5e381`, SHA256 `87dd83dbd82c562eeae62d4c0ad4b6ba3d054c5e602c42fa63967fb360a0bd28`. PR/merge 없음.',
      '- 공식 train만 사용, 평가31개 performance ID 및 모든 다른키트·조각 제외. 내부 검증은 drummer3 전체 분리: 연주/세션/드러머 겹침0. 사용자 악보·영상·파생물은 학습/내부 검증 미사용.',
      '- 소스 train1833개/675연주/43키트/20.006247h, validation63개/38연주/0.505187h. 실제 지도 train18.353963h/26510구간, validation0.483102h/713구간. velocity32미만 타격106656개(train)/327개(validation)를 허용구간 안에서 모두 보존.',
      '- 원본 MIDI의39/54/56은 공식 Roland/FIX-A에 없어 임의 GM 변환을 하지 않았다. 공식 MIDI-only zip SHA를 확인하고 train35217개/43키트를 전수 감사했다. 미지원음이 있는 연주 전체를 버리면 정상 비검증용자료4.293h가 모두 짧은필인이라, 본 학습 전 입력구간 품질 규칙으로 바꿨다: 미지원 onset이 입력2.56초 또는 직전2.56초에 있으면 **구간 전체** 제외. 평가 연주는 이와 별도로 모든 키트·구간 전체를 차단한다. 허용 chunk index/규칙을 `25cb644`로 본 학습 전에 고정했다.',
      '- 원음+고정htdemucs 쌍186개(train소스2.037326h/validation0.059246h). 학습용반주1049744/780388/897307과 내부검증1420697은 서로 다르며 평가4곡과 겹침0. pair를 가진 녹음은 원음/stem을50:50 선택한다.',
      '- 보관된 E-GMD 원본9,716,464,568bytes(품질 실험 중 받은 미사용 원본 포함), 성공Range응답7,046,823,337bytes + MIDIzip107,076,192bytes + STAR32,290,936bytes. 중단된 Range 탐색 전송량은 이 성공자산 집계에 포함하지 않는다. 내려받기 전 디스크 여유705,397,665,792bytes,150GB 초과 다운로드 없음.',
      '- smoke100 optimizer steps: batch1/누적4/BF16/LR1e-5. 초기10 제외0.109478527초/step, PyTorch reserved1,621,098,496/allocated1,418,029,056bytes; 평균손실2.585306→1.561493, smoke부분집합 NLL2.075927→1.399188. 본 학습과 구분한다. smoke부분집합 성공응답24,279,341bytes; 당시 병행CPU다운로드 전체전송량은 미측정.',
      f'- 본 학습: 원본 tau-0.8에서 시작, LR1e-5/BF16/batch1·누적4, 가중 복원 표본19883steps(3epoch상당), norm1, patience3. 현재 로그step{latest["step"]}/{latest["total"]}, 안전저장step{checkpoint["step"]}; 최근100step평균{checkpoint["seconds_per_step"]:.6f}초/step. optimizer학습시간 환산약{checkpoint["seconds_per_step"]*checkpoint["total"]/3600:.2f}h+검증·저장·사용자작업 양보. 진행표 ETA는 추정이며 중단/양보 시 늘어난다.',
      f'- 본 내부검증 NLL **{checkpoint["baseline_nll"]:.6f}→{checkpoint["best_nll"]:.6f}**(최신검증step{checkpoint["val_history"][-1]["step"]}, 최종 선택 전). 사전해시순128개 허용구간으로 NLL 측정, stem 구간은 원음/stem 평균. C의 후처리 F1 비교는 아직 하지 않았다.',
      f'- 메모리: 본 학습 Windows 전용VRAM 최대표본{max(windows):,}bytes, 현재 프로세스 PyTorch 최대reserved{latest["max_reserved_bytes"]:,}/allocated{latest["max_allocated_bytes"]:,}bytes. 앞선 stem준비 최대reserved4,766,826,496bytes/Windows 최대관측5,000,933,376bytes. allocator상한7.5GiB+9GB 초과검사. 모두9GB 이내 관측. WDDM nvidia-smi per-process VRAM은N/A여서 Windows카운터와 PyTorch를 구분한다.',
      f'- 실제 재개:750step에서 모델/AdamW/스텝/Python·표본추출·PyTorch·CUDA RNG를 복원해 계속 실행했다. 추가 손실 비트일치 검사는 **FAIL:7/7 불일치,max절대차{max_delta:.9f}**. 원인 미확정, 기준 완화 없음. 최종 선택 체크포인트의 평가재현 F2는 별도 미검증이다. 비트단위 학습 재현을 보장하지 않는다.',
      f'- 학습PID `{process["pid"]}`, 로그 `{process["log"]}`, 체크포인트 `var/models/finetune/run/last.pt`(250step/내부검증마다 원자 저장), 경량메타 `last.json`. CPU감시기가 진행표를 최대15분마다 유지한다. 8000 PID25300을 보존하며 사용자 작업 활성 시 GPU 단위작업 사이에 양보한다.','',
      '| 게이트/검사 | 결과 | 현재 근거/남은 일 |','|---|---|---|',
      '| G1 전체 | 미검증 | 관련CPU테스트20 passed. 전체테스트는 C 후 실행 |',
      f'| G2 | PASS | 새 코드 별도포트{health["port"]} /health200, 사용자8000 PID25300 보존 |',
      '| G3/G4/G7/G8 | 미측정 | 원본/미세조정 최종1회 비교는 C 대기. 기존ROUND-03 절대FAIL을 이번PASS로 바꾸지 않음 |',
      '| G5/G6 | 미검증 | 최종 기보 전곡/실제모델 E2E는 C 후 |',
      '| R1/R2/R3/R6 실제4곡 | 미측정 | C에서 원본 대 미세조정, 아직 곡자료를 열어 선택하지 않음 |',
      '| F1 누출 | 현 학습 입력 검사PASS | 성능ID/드러머/세션 겹침0, 사용자자료0. 최종검사도 유지 |',
      '| F2 최종평가 재현 | 미검증 | 선정 전. 추가 학습재개 비트일치7/7 불일치 FAIL을 별도로 유지 |',
      '| F3 되돌리기 | CPU검사PASS/실모델미검증 | 원본강제/가중치부재fallback/SHA별 캐시분리 구현·검사, C 후 실제모델 확인 |',
      '| 기본 모델 | 원본 유지 | C의 사전 적용규칙 판정 전. 미세조정은 아직 기본값 아님 |','',
      'ROUND-03 원본의 기존 보고값(이번 재측정 아님): G3=.754614/G4=.737640, G7 crash/ride/open/closed/tom=.446281/.279755/.588235/.597586/.635714, G8=.173333/.422018/.507772. 실제확인용 K/S/H는 Shut down Lv2=.731293/.965517/.773639, 청록Lv2=.984985/.990512/.875181, R6 open/crash/fill=.574219/.557377/.737327. 미세조정 대응값은 전부 미측정이며 이를 보고 체크포인트를 고르지 않는다.','',
      '재개/계속 방법: 먼저 진행표·status.json·round04-process.json과 위 로그를 확인한다. PID가 살아 있으면 중복실행하지 않는다. 종료된 경우에만 아래 명령(저장소 루트 PowerShell):','',
      '```powershell','& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch round04 training.workflow --resume','```','',
      '본 학습이 끝나면 `var/logs/finetune/handoff.json`을 읽고 [training/README.md](../../../training/README.md)의 C 순서를 따른다: `training.internal`로 내부검증8조합만 비교→selection/SHA/보고 커밋·push→`training.activate` 후 runtime-config 커밋·push→`training.final`로 최종평가1회→G1/G2/G6/F2/F3·보호·최종보고 완료. C 도구는 준비됐지만 실제 평가에 아직 실행하지 않았다. 본 학습 종료 후 자동으로 동결평가를 시작하지 않는다. 원본 실제곡은 ROUND-03 동결 결과 재사용임을 명시해야 한다.','',
      '라이선스: [E-GMD](https://magenta.tensorflow.org/datasets/e-gmd) Google LLC CC BY4.0; [ADT_STR](https://github.com/pier-maker92/ADT_STR) 및 파생가중치 CC BY-SA4.0. [STAR](https://zenodo.org/records/15690078) 학습1049744 CC BY-SA3.0,780388/897307 CC BY-NC-SA3.0, 검증1420697 CC BY-NC3.0(원문 로컬 보존). 로컬 승인 실험이며 가중치·데이터 커밋/배포 없음. 공개/상용배포 전 별도 NC/SA 조건 검토가 남는다.','',
      '보호 범위 예외: 초기 AGENTS 경로 탐색이 실수로C:/Project 전체에서 실행되어 다른 프로젝트AGENTS 경로2개가 출력됐다. 본문 미열람, 이후 drumscribe로 한정. 외부프로젝트 접근0이라고 주장하지 않는다. 시스템설정 변경 없음. 외부에서 추가한 docs/ai/instructions/ROUND-05-PREP.md는 변경·스테이징하지 않았다. 사용자 PDF·영상 원본 수정/이동/삭제 없음.','',
      '남은 우려/결정: 학습·C가 끝나지 않아 성능향상/기본적용 판단 미완료. 미지원음 구간 제외로 데이터 분포가 달라졌고 내부검증 약한타격327개는 제한적이다. 재개 손실 비트일치 FAIL 원인과 최종 F2를 확인해야 한다. 정확도 FAIL 수용과 가중치 공개·상용 사용 결정은 최종 결과 후 사용자 몫이다.','',
      'push한 커밋(이 보고 갱신 커밋 직전 목록):','','```text',commits,'```',''
    ]
    (ROOT/'docs/ai/results/ROUND-04.md').write_text('\n'.join(lines),encoding='utf-8')
    update('B',f'본 학습 계속 실행 PID{process["pid"]}; 최신로그{latest["step"]}/{latest["total"]}, 안전체크포인트{checkpoint["step"]}. 내부NLL{checkpoint["baseline_nll"]:.6f}→{checkpoint["best_nll"]:.6f}; C 미실행. 로그 `{process["log"]}`.',
           step=latest['step'],total=latest['total'],loss=latest['loss'],validation=checkpoint['best_nll'],eta=current['eta'],persist=False)
    print(dict(step=latest['step'],checkpoint=checkpoint['step'],baseline_nll=checkpoint['baseline_nll'],best_nll=checkpoint['best_nll'],train_windows_vram=max(windows),session_ended=end_session),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--end-session',action='store_true');a=p.parse_args();main(a.end_session)
