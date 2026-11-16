# ROUND-04 재개·검증 절차

사용자 서버 8000(PID25300)을 종료하지 않는다. `main`/지시서/고정 평가 목록·정답을 수정하지 않는다. GPU 작업은 한 번에 하나, 사용자 작업이 있으면 대기한다. 모든 명령은 저장소 루트 PowerShell에서 실행한다. 아래 `python`은 전부 `C:/Users/ho270/anaconda3/envs/drumscribe/python.exe`다.

1. `docs/ai/progress/ROUND-04.md`, `var/logs/finetune/status.json`, `var/logs/finetune/round04-process.json` 및 그 안의 로그를 먼저 확인한다. PID가 살아 있으면 재실행하지 않는다. 다운로드 로그와 `evaluation/datasets/finetune/downloads/summary.json`도 확인한다.
2. 본 학습 프로세스가 종료·중단되었으면 아래 명령으로 세션과 분리하여 이어간다. 파일 잠금이 중복 실행을 거부한다. CPU 데이터 준비는 완성 파일을 재사용하며, 학습은 `last.pt`에서 모델·AdamW·Python/표본추출/PyTorch/CUDA RNG·진행 스텝을 복원한다. 250 optimizer steps마다 및 내부 검증마다 원자적으로 저장한다. 로그는 `var/logs/finetune/`에 남는다. 진행표는 15분마다 자동 갱신된다.

```powershell
& C:/Users/ho270/anaconda3/envs/drumscribe/python.exe -m training.launch round04 training.workflow --resume
```

3. 원본 가중치 재구성은 기존 `scripts/fetch_models.py`. 미세조정 재구성은 커밋된 `training/manifest.json`, `training/backing.json`, `training/round04.json`을 사용해 `python -m training.prepare download` 후 위 명령을 실행한다. 새 실험을 재현하려면 기존 `var/models/finetune/run*/`를 보존한 채 별도 checkout에서 실행한다. 기록된 목록을 재선정하지 않는다.
4. 학습이 끝나면 `var/logs/finetune/handoff.json`에 원본/최상 내부 검증 NLL과 체크포인트 SHA가 기록된다. 초기 LR 1e-5, 개선이 없을 때만 원본에서 3e-6, 1e-6으로 최대 두 번 더 시도한다. 최저 내부 NLL, patience3, BF16 batch1·누적4, norm1.0, 21903 optimizer steps(가중 복원 표본추출3epoch상당). 실제 본 데이터 속도가24h를 넘으면 원래/축소 계획을 즉시 보고하고 줄인다. 시험 모델은 본 학습 초기화에 사용하지 않는다.
5. **C는 자동 실행하지 않는다.** 다음 세션은 학습 완료 후 내부 검증에서만 원본/최상 체크포인트의 onset F1·세부 F1·velocity별 재현율을 측정하고, 탐 spectral_adaptive on/off × 햇 sustain050 on/off × 약한 타격 2차 경로 on/off의8조합을 비교한다. 내부 F1(기본 micro 우선, 세부 macro 다음, 기존 조합 우선 동률 처리)으로 고른1개 조합·가중치 SHA·고정 명령을 **평가 전에 커밋·푸시**한다. 모델 체크포인트는 최저 내부 NLL1개만 사용한다. 내부 검증의 모든 입력·정답은 train에서 분리한 drummer3; 사용자 곡·동결 평가를 여기서 읽지 않는다.
6. 고정 후에만 기존 G3/G4/G7/G8 목록과 `var/real/{shutdown,cheongrok}/lv{1,2}`에 대해 원본과 미세조정 각1회 측정한다. 사용자의 원본 PDF/영상은 읽기 전용이며 새 파생물은 `var/real/`에만 쓴다. 같은 결과를 재집계·재현 확인하는 것은 가능하지만 결과를 보고 체크포인트·후처리·설정을 다시 선택하지 않는다. 매칭은 기존 onset±50ms 일대일/원시시각, 실제 곡은 기존 reference-clock 16분격자다. 약한 타격을 제외하지 않는다.
7. ROUND-04 적용 규칙 그대로: G3/G4 micro 둘 다 비감소, 둘 중 하나 +.01 이상, G7/G8/R3/R6 각 항목 -.01 초과 회귀 없음일 때만 기본 적용. 아니면 원본 기본과 선택 가능한 미세조정 설정을 구현한다. 항상 원본 강제 설정과 가중치 부재 fallback, 모델SHA 포함 캐시 분리를 검증한다. 원본8000은 재시작하지 않는다. 검증 서버는 다른 포트다.
8. 전체 pytest/G2별도포트/G5전곡/G6실제모델/F1누출/F2재현/F3되돌리기를 순차 검증하고 `docs/ai/results/ROUND-04.md`에 측정 PASS/FAIL을 작성한다. 미측정은 N/A·미검증으로 구분하고 측정 FAIL을 낮춰 통과시키지 않는다. 변경을 커밋·푸시하되 PR/merge는 만들지 않는다.

데이터와 가중치는 커밋하지 않는다. E-GMD는 Google LLC CC BY4.0, ADT_STR 및 미세조정 파생 가중치는 CC BY-SA4.0(원저자 표시). STAR 반주는 각 곡별 원문 라이선스를 확인·보존하며 평가4곡 및 validation 반주곡과 중복하지 않는다. 학습반주1049744는CC BY-SA3.0, 780388/897307은CC BY-NC-SA3.0, 내부검증반주1420697은CC BY-NC3.0. 이번 로컬 실험은 공개배포가 아니다. ADT_STR의CC BY-SA4.0 조건이 반주의 별도 권리까지 해소한다는 주장은 하지 않으며, 파생가중치 공개/상용배포 전에는 NC/SA 조건 검토가 남는다. Windows WDDM `nvidia-smi`는 프로세스별 메모리가 N/A여서 PyTorch allocated/reserved와 총 장치 메모리는 별도로 보고한다. Windows GPU Process Memory 성능카운터로 현재 프로세스 전용VRAM을 표본 측정해9GB 초과 시 중단한다. allocator 상한7.5GiB, 실제 smoke예약1.621GB로9GB 예산에 여유를 둔다.

초기20.006h 목록의 원본 MIDI 감사에서 공식 Roland 표/FIX-A에 없는39/54/56을 발견했다. 의미를 GM으로 추정하거나 타격을 버리지 않고 해당142개 performance 전체/모든키트를 제외했다. `training/quality-exclusions.json`에 고정하고 이미 확인한 정상 performance만 원래 해시순서로 다시 채웠다. 본 학습은20.029079h/2661recordings, drummer3 내부검증0.507677h/64recordings다. 최초 smoke는 이 본 학습과 별개이며 원본 가중치에서 본 학습을 다시 시작한다.
