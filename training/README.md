# ROUND-04 재개·검증 절차

사용자 서버 8000(PID25300)을 종료하지 않는다. `main`/지시서/고정 평가 목록·정답을 수정하지 않는다. GPU 작업은 한 번에 하나, 사용자 작업이 있으면 대기한다. 모든 명령은 저장소 루트 PowerShell에서 실행한다. 아래 `python`은 전부 `C:/Users/ho270/anaconda3/envs/drumscribe/python.exe`다.

1. `docs/ai/progress/ROUND-04.md`, `var/logs/finetune/status.json`, `var/logs/finetune/round04-process.json` 및 그 안의 로그를 먼저 확인한다. PID가 살아 있으면 재실행하지 않는다. 다운로드 로그와 `evaluation/datasets/finetune/downloads/summary.json`도 확인한다.
2. 본 학습 프로세스가 종료·중단되었으면 아래 명령으로 세션과 분리하여 이어간다. 파일 잠금이 중복 실행을 거부한다. CPU 데이터 준비는 완성 파일을 재사용하며, 학습은 `last.pt`에서 모델·AdamW·Python/표본추출/PyTorch/CUDA RNG·진행 스텝을 복원한다. 250 optimizer steps마다 및 내부 검증마다 원자적으로 저장한다. 로그는 `var/logs/finetune/`에 남는다. 진행표는 15분마다 자동 갱신된다.

```powershell
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch round04 training.workflow --resume
```

3. 원본 가중치 재구성은 기존 `scripts/fetch_models.py`. 미세조정 재구성은 커밋된 `training/manifest.json`, `training/backing.json`, `training/round04.json`을 사용해 `python -m training.prepare download` 후 위 명령을 실행한다. 새 실험을 재현하려면 기존 `var/models/finetune/run*/`를 보존한 채 별도 checkout에서 실행한다. 기록된 목록을 재선정하지 않는다.
4. 학습이 끝나면 `var/logs/finetune/handoff.json`에 원본/최상 내부 검증 NLL과 체크포인트 SHA가 기록된다. 초기 LR 1e-5, 개선이 없을 때만 원본에서 3e-6, 1e-6으로 최대 두 번 더 시도한다. 최저 내부 NLL, patience3, BF16 batch1·누적4, norm1.0, **19883 optimizer steps**(허용26510구간을 가중 복원 표본추출3epoch상당). 실제 본 데이터 속도가24h를 넘으면 원래/축소 계획을 즉시 보고하고 줄인다. 시험 모델은 본 학습 초기화에 사용하지 않는다. NLL은 내부검증713개 허용구간 중 사전해시순128개에서 측정하며, stem이 있는 구간은 원음/stem 손실 평균이다. C의 후처리 비교는 전체 허용 내부검증 구간을 사용한다.
5. **C는 자동 실행하지 않는다.** 다음 세션은 학습 완료 후 내부 검증에서만 원본/최상 체크포인트의 onset F1·세부 F1·velocity별 재현율을 측정하고, 탐 spectral_adaptive on/off × 햇 sustain050 on/off × 약한 타격 2차 경로 on/off의8조합을 비교한다. 내부 F1(기본 micro 우선, 세부 macro 다음, 기존 조합 우선 동률 처리)으로 고른1개 조합·가중치 SHA·고정 명령을 **평가 전에 커밋·푸시**한다. 모델 체크포인트는 최저 내부 NLL1개만 사용한다. 내부 검증의 모든 입력·정답은 train에서 분리한 drummer3; 사용자 곡·동결 평가를 여기서 읽지 않는다.
6. 고정 후에만 기존 G3/G4/G7/G8 목록과 `var/real/{shutdown,cheongrok}/lv{1,2}`에 대해 원본과 미세조정 각1회 측정한다. 사용자의 원본 PDF/영상은 읽기 전용이며 새 파생물은 `var/real/`에만 쓴다. 같은 결과를 재집계·재현 확인하는 것은 가능하지만 결과를 보고 체크포인트·후처리·설정을 다시 선택하지 않는다. 매칭은 기존 onset±50ms 일대일/원시시각, 실제 곡은 기존 reference-clock 16분격자다. 약한 타격을 제외하지 않는다.
7. ROUND-04 적용 규칙 그대로: G3/G4 micro 둘 다 비감소, 둘 중 하나 +.01 이상, G7/G8/R3/R6 각 항목 -.01 초과 회귀 없음일 때만 기본 적용. 아니면 원본 기본과 선택 가능한 미세조정 설정을 구현한다. 항상 원본 강제 설정과 가중치 부재 fallback, 모델SHA 포함 캐시 분리를 검증한다. 원본8000은 재시작하지 않는다. 검증 서버는 다른 포트다.
8. 전체 pytest/G2별도포트/G5전곡/G6실제모델/F1누출/F2재현/F3되돌리기를 순차 검증하고 `docs/ai/results/ROUND-04.md`에 측정 PASS/FAIL을 작성한다. 미측정은 N/A·미검증으로 구분하고 측정 FAIL을 낮춰 통과시키지 않는다. 변경을 커밋·푸시하되 PR/merge는 만들지 않는다.

데이터와 가중치는 커밋하지 않는다. E-GMD는 Google LLC CC BY4.0, ADT_STR 및 미세조정 파생 가중치는 CC BY-SA4.0(원저자 표시). STAR 반주는 각 곡별 원문 라이선스를 확인·보존하며 평가4곡 및 validation 반주곡과 중복하지 않는다. 학습반주1049744는CC BY-SA3.0, 780388/897307은CC BY-NC-SA3.0, 내부검증반주1420697은CC BY-NC3.0. 이번 로컬 실험은 공개배포가 아니다. ADT_STR의CC BY-SA4.0 조건이 반주의 별도 권리까지 해소한다는 주장은 하지 않으며, 파생가중치 공개/상용배포 전에는 NC/SA 조건 검토가 남는다. Windows WDDM `nvidia-smi`는 프로세스별 메모리가 N/A여서 PyTorch allocated/reserved와 총 장치 메모리는 별도로 보고한다. Windows GPU Process Memory 성능카운터로 현재 프로세스 전용VRAM을 표본 측정해9GB 초과 시 중단한다. allocator 상한7.5GiB, 실제 smoke예약1.621GB로9GB 예산에 여유를 둔다.

초기20.006h 목록의 원본 MIDI 감사에서 공식 Roland 표/FIX-A에 없는39/54/56을 발견했다. 공식MIDI전용zip의 SHA를 검증한 뒤 **train35217개 MIDI/모든43키트**를 감사했다(평가MIDI열람0). 전체연주 제외로는 비검증용4.293h의 짧은 필인만 남아, 본 학습 전에 **지도 구간 품질 규칙**을 고정했다: 2.56초 입력에 미지원음 onset이 있거나 직전2.56초에 미지원음이 있으면 입력구간 전체를 제외한다. 허용한 구간 안의 약한 음표·velocity는 모두 유지한다. 이는 평가 연주 전체/다른키트/조각을 차단하는 누출 규칙과 별개다. `training/manifest.json`에 허용 chunk index까지 커밋했다. 원본소스 train20.006247h/1833개·validation0.505187h/63개, 실제 지도 train18.353963h/26510구간·validation0.483102h/713구간이다. train의 velocity32미만106656개를 보존한다. 최초 smoke는 별개이며 본 학습은 원본 가중치에서 시작했다.

C 이어가기(본 학습 완료 후에만, GPU순차):

```powershell
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch internal training.internal
# 내부비교가 끝나면 training/selection.json, docs/verification/round-04-internal.json을 커밋·push
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.activate
# docs/runtime-config.json을 커밋·push한 후에만 최종평가
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch final training.final
```

`training.final`은 원본/미세조정 고정 공개세트, 실제4곡 HTTP, G5 및 적용 규칙 판정까지만 한다. 이후 G1 전체테스트/G2 별도포트/G6/F2 신선한 재현/F3 실제모델 되돌리기/보호검사/최종결과 문서를 반드시 마쳐야 한다. 원본 실제곡은 ROUND-03의 동결 원본 결과를 비교 기준으로 재사용한다고 명시한다. ROUND-04의 C와 후속 검사는 완료했으며 [최종 결과](../docs/ai/results/ROUND-04.md)에 판정을 기록했다. 기존 ledger/선택을 보존하고 이미 본 평가 결과로 새 선택을 하지 않는다. 설정으로 원본 강제는 `DRUMSCRIBE_TRANSCRIBER=original`(프로세스 환경) 또는 runtime-config의 `transcription_checkpoint=original`; 가중치가 없으면 자동 원본이다. `finetuned`를 명시하면 미세조정을 선택한다.

학습 재개는 위 단일명령이 CPU 전용 `training.watch`도 띄워 진행표를 유지한다. `last.json`은 다음 체크포인트부터 스텝/NLL/속도/VRAM 표본을 가볍게 확인할 수 있는 메타데이터다. `session-handoff.json`이 있으면 감시 프로세스가 세션 종료·C 대기 문구를 유지한다. 본 학습 종료 후 watcher도 끝난다. 재개 준비의 MIDI→token 인덱스 생성은 CPU에서 수분 걸릴 수 있으며, 이때 초기 로그가 잠시 비어 있을 수 있다. 중복 GPU 프로세스를 띄우지 않는다.

세션 수명 분리: 단순 DETACHED_PROCESS/CREATE_NEW_PROCESS_GROUP만으로는 Codex의Windows Job 안에 남는 것을 실제 점검에서 발견했다. 최종 launcher는 기존WMI `Win32_Process.Create`를 ShowWindow0으로 호출해 숨김 worker를 만들며, worker가 `IsProcessInJob=False`를 확인해야 실행한다. 시스템서비스/레지스트리/작업스케줄러 설정은 바꾸지 않는다. 실제 학습·CPU감시 프로세스의 Job 외부 상태는 `docs/verification/round-04-protections.json`과 process.json에 기록한다.

750step 체크포인트 복원 후 다음7개 기록스텝의 loss를 대조한 추가 비트일치 검사는 FAIL(7/7불일치,max절대차0.002026960). 모델/optimizer/RNG/스텝 복원으로 학습은 계속되지만 비트단위 학습 궤적 재현은 보장하지 않는다. 근거 `docs/verification/round-04-resume.json`; 기대값/허용오차를 바꾸지 않았다. 이는 최종 체크포인트의 평가재현 F2와 별도이며 F2는 C에서 검증해야 한다.

최종평가 후 재현·되돌리기 검사는 아래 순서로 GPU 한 작업씩 실행한다. `evaluation`은 이전에 분리한 동일 stem을 입력으로 모든 공개 세트와 실제4곡을 **새로 채보**하며, 원시 이벤트와 재집계 수치의 완전 일치를 검사한다(오차 허용 없음). 실제 곡은 박자 추적·기보도 다시 실행한다. 체크포인트와 후처리는 변경하지 않는다. `missing`은 별도 프로세스에서 가중치 경로 한 개를 실제로 없는 디렉터리로 지정해 원본 모델 추론을 확인한다. 설치된 가중치나 사용자 서버 설정은 옮기거나 변경하지 않는다.

```powershell
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch reproduce training.reproduce evaluation
# reproduce 프로세스 종료와 docs/verification/round-04-reproduction.json을 확인한 다음:
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.reproduce original
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.reproduce missing
```

기본 모델 선택은 `docs/runtime-config.json`의 `transcription_checkpoint` 또는 프로세스 환경 `DRUMSCRIBE_TRANSCRIBER` 하나로 `original`/`finetuned`를 지정한다. 학습 재구성 명령·난수·고정 목록은 위 절차와 `round04.json`, `manifest.json`, `backing.json`에 있으며 학습 재개의 비트 불일치 기록은 최종 추론 재현 결과와 함께 계속 보고한다.
