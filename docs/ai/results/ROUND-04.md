즉시 보고: ROUND-04 A→B→C 완료. 기본 원본 유지(사전 적용규칙 불충족). G3/G8/R3/R6 FAIL; 학습재개 비트일치 7/7 FAIL(maxΔ=0.002026960). 최종 체크포인트 평가재현 F2=PASS.

# ROUND-04 최종 결과

기록: 2026-11-16 22:18 KST. 브랜치 `feat/round-04-finetune`; main `6368efc` 보존, PR·merge 없음.

## 학습과 내부 선택

- 공식 E-GMD train만 사용. 원본소스 train 20.006247h/1833개·675연주/43키트, 내부검증 0.505187h/63개·38연주. drummer3 전체를 내부검증으로 분리했다. 실제 지도 입력 train 18.353963h/26510구간, validation 0.483102h/713구간이다.
- 평가 31개 performance와 모든 다른 키트·조각을 제외했다. 학습/내부검증/평가 연주 겹침 0, train/validation 세션·드러머 겹침 0. 준비된 1896개 실제 입력의 메타데이터·데이터셋 경로·stem SHA도 재검사했다. 사용자 곡·PDF·영상과 그 파생물을 학습/내부검증에 쓰지 않았다. [F1 근거](../../verification/round-04-leakage.json).
- 공식 Roland/FIX-A에 없는 39/54/56은 임의 대응하지 않았다. 공식 train 35217개 MIDI/43키트를 감사한 뒤 본 학습 전에 입력 2.56초 및 직전 2.56초에 미지원 onset이 있는 구간 전체를 제외하는 규칙과 allowed_chunks를 커밋했다(`25cb644`). 허용 구간의 velocity<32 106656개(train)/327개(validation)를 모두 보존했다.
- 원음/고정 htdemucs stem 쌍 186개(train 소스 2.037326h/validation 0.059246h), 해당 녹음에서 원음/stem 50:50. 학습반주 1049744/780388/897307, 검증반주 1420697은 서로 및 평가곡과 겹침 0. 보관 원본 9,716,464,568bytes, 성공 Range 응답 7,046,823,337bytes+MIDIzip107,076,192bytes+STAR32,290,936bytes. 중단 Range 전송량은 집계에 포함하지 않았다. 150GB 초과 다운로드 없음.
- 시험 학습 100 optimizer steps, batch1/누적4/BF16/LR1e-5: 초기10 제외 0.109479s/step, reserved1,621,098,496bytes/allocated1,418,029,056bytes, 평균손실2.585306→1.561493, 별도 smoke부분집합 NLL2.075927→1.399188. 본 학습은 smoke 가중치를 쓰지 않고 원본에서 시작했다.
- 본 학습 계획19883steps(가중복원 표본3epoch상당), LR1e-5/seed34004/BF16/batch1·누적4/norm1.0/patience3. 14500steps에서 정상 조기종료; 마지막 NLL=0.760021, 최저 step13000 NLL=0.754290. 설정 변경 재시도 없음. 로그 RESULT/무오류, last.pt의 모델·optimizer·RNG·스텝/설정/manifest 해시 및 best SHA를 검증했다. [완료 근거·곡선](../../verification/round-04-training-completion.json).
- 본 학습 속도 0.223497s/step, PyTorch 최대reserved=1,635,778,560bytes/allocated=1,418,962,944bytes, Windows 전용VRAM 최대관측=1,882,443,776bytes. 9GB 이내. WDDM nvidia-smi per-process N/A와 구분한다.
- 내부 NLL **2.409422→0.754290**(사전 해시순128개 clean chunks, stem 평균). C에서는 전체 허용 내부검증을 인접 구간끼리 합친 원음/stem 70입력에서 양 모델×8조합 비교: 기본 micro-F1 **0.829732→0.973324**. 세부 macro와 기존조합 동률 순서를 적용했다. [8조합 전체·velocity](../../verification/round-04-internal.json).
- 선택은 **w0t1h0**: overlap, 탐 spectral_adaptive ON, 하이햇 sustain050 OFF, 약한타격2차 OFF. 이는 정답에서 약한 타격을 제외한다는 뜻이 아니다. 최저 내부 NLL 체크포인트 한 개만 사용했다. 내부 선택·모든 체크포인트 구성파일 SHA는 `363c057`, runtime 설정은 `51b7239`로 평가 전에 commit/push했다. 이후 선택 파일 SHA는 그대로다.
- 선택 가중치 SHA256: `161ac8f3b32deb5e27f48875f5846cc327e30c9138fab6a76f1d0656e089f701`. 가중치·데이터는 커밋하지 않았다.

## 동결 공개 세트: 원본 대 미세조정

원본 공개세트는 ROUND-03 동결 예측을 같은 설정으로 재집계했다. G3/G4/G7/G8 전 수치가 ROUND-03 최종값과 완전 일치했다. 미세조정은 고정 뒤 한 번 측정했다. 아래는 양자화 전 onset ±50ms, 같은 클래스 일대일, 모든 velocity 기준이다. [원본](../../verification/round-04-public-original.json), [미세조정](../../verification/round-04-public-finetuned.json), [기준 일치](../../verification/round-04-baseline-parity.json).

| 항목 | 원본 | 미세조정 | 기준/판정 |
|---|---:|---:|---|
| G3 micro-F1 | 0.754614 | 0.838113 | 0.85 / FAIL |
| G3 kick | 0.873455 | 0.901357 | ≥0.75 |
| G3 snare | 0.740581 | 0.842661 | ≥0.75 |
| G3 hat | 0.688899 | 0.794655 | ≥0.75 |
| G3 곡별 평균 | 0.741478 | 0.833610 | ≥0.8 |
| G4 micro-F1 | 0.737640 | 0.814542 | 0.75 / PASS |
| G4 kick | 0.836474 | 0.881463 | ≥0.65 |
| G4 snare | 0.723308 | 0.798082 | ≥0.65 |
| G4 hat | 0.694122 | 0.789326 | ≥0.65 |
| G4 곡별 평균 | 0.748477 | 0.821513 | ≥0.7 |
| G7 crash (n=46) | 0.446281 | 0.819277 | PASS ≥.60/n≥30 |
| G7 ride (n=686) | 0.279755 | 0.927757 | PASS ≥.60/n≥30 |
| G7 open_hat (n=238) | 0.588235 | 0.735010 | PASS ≥.60/n≥30 |
| G7 closed_hat (n=1550) | 0.597586 | 0.738546 | PASS ≥.60/n≥30 |
| G7 tom (n=165) | 0.635714 | 0.904459 | PASS ≥.60/n≥30 |
| G8 high_tom (n=112) | 0.173333 | 0.429448 | FAIL ≥.60/n≥30 |
| G8 mid_tom (n=39) | 0.422018 | 0.434783 | FAIL ≥.60/n≥30 |
| G8 floor_tom (n=101) | 0.507772 | 0.729064 | PASS ≥.60/n≥30 |

G3는 micro .85에 미달했다. G4와 G7은 이번 미세조정에서 PASS이나, 기본 모델은 아래 적용규칙 때문에 원본이다. G8 하이·미드 탐은 .60 미달이다. 기본 원본의 기존 G3/G4/G7/G8 FAIL은 그대로 남는다. 개별 탐/밴드 세부수치·혼동표는 공개세트 JSON에 포함했다.

## 실제 4곡: R1/R2/R3/R6

원본 실제곡은 ROUND-03 최종 raw/beat/notation 결과를 재사용했으며 새 원본 추론은 하지 않았다. 미세조정은 각 곡을 별도포트 HTTP 업로드→고정 Demucs 분리→채보→기보로 한 번 측정했다. 정답은 기존 reference-clock 16분격자 그대로다. Lv1의 과거 tuning 이름은 이번 선택용으로 사용했다는 뜻이 아니다. 사용자 원본 PDF·영상은 이번에 열거나 변경할 필요가 없었고, 새 파생물은 승인된 `var/real/{shutdown,cheongrok}` 안에만 썼다. [전체 지표](../../verification/round-04-real.json).

| 곡/레벨 | BPM 오차% 원본→미세조정 | 마디차 원본→미세조정 | 첫강박오차s 원본→미세조정 | K/S/H F1 원본→미세조정 |
|---|---|---|---|---|
| shutdown Lv1 | 0.000501→0.000571 | 1→0 | 0.001338→0.002209 | 0.820513/0.943820/0.783420→0.835772/0.957265/0.752784 |
| shutdown Lv2 | 0.001705→0.000994 | 1→0 | 0.000649→0.001218 | 0.731293/0.965517/0.773639→0.746114/0.943820/0.586698 |
| cheongrok Lv1 | 0.001718→0.002570 | 0→0 | 0.006470→0.004805 | 0.972973/0.969072/0.947536→1.000000/0.979167/0.827712 |
| cheongrok Lv2 | 0.002396→0.003041 | 1→1 | 0.003123→0.004226 | 0.984985/0.990512/0.875181→1.000000/0.984906/0.761905 |

R1: 각 곡 BPM±2%, R2: 마디±2/첫강박≤16분1칸 — 모두 PASS. R3 확인용 Lv2는 킥≥.80/스네어≥.80/하이햇≥.65: Shut down 킥·하이햇 미달로 FAIL, 청록은 PASS.

| R6 청록 Lv2 | n | 원본 | 미세조정 | 판정 |
|---|---:|---:|---:|---|
| open_hat | 356 | 0.574219 | 0.652632 | PASS |
| crash | 18 | 0.557377 | 0.361702 | FAIL |
| ride | 0 | N/A | 0.000000 | 표본 부족/판정 제외 |
| tom | 4 | 0.000000 | 1.000000 | 표본 부족/판정 제외 |
| 필인 전체 micro | 198 | 0.737327 | 0.869792 | PASS ≥.50 |

R6는 크래시 .50 미달로 FAIL. 라이드 n0/탐 n4는 고정된 최소10타격에 미달하므로 성능해결의 근거로 삼지 않는다.

## 세기 구간별 검출률

전체 정답과의 같은 클래스 일대일 매칭을 먼저 확정한 뒤 reference velocity로 나눴다. 약한 타격은 제외하지 않았다.

| 세트 | velocity | 원본 TP/n (recall) | 미세조정 TP/n (recall) |
|---|---|---|---|
| drums_only | 0~31 | 233/955 (0.243979) | 416/955 (0.435602) |
| drums_only | 32~63 | 1297/2201 (0.589278) | 1819/2201 (0.826443) |
| drums_only | 64~95 | 956/1524 (0.627297) | 1301/1524 (0.853675) |
| drums_only | 96~127 | 1105/1454 (0.759972) | 1245/1454 (0.856259) |
| band_mix | 0~31 | 202/759 (0.266140) | 297/759 (0.391304) |
| band_mix | 32~63 | 874/1730 (0.505202) | 1168/1730 (0.675145) |
| band_mix | 64~95 | 577/1064 (0.542293) | 807/1064 (0.758459) |
| band_mix | 96~127 | 675/894 (0.755034) | 748/894 (0.836689) |

## 적용과 되돌리기

**기본 모델은 원본 유지.** 사전 고정 규칙의 G3/G4 비감소 및 하나+.01 조건은 충족(+.083498/+.076902)했지만, 보호항목 회귀가 .01을 넘었다: Shut down Lv2 snare -.021697/hat -.186941, 청록 Lv2 hat -.113277, 청록 Lv2 crash -.195675. 결과를 본 뒤 체크포인트·후처리를 바꾸지 않았다. [규칙별 판정·모든 delta](../../verification/round-04-adoption.json).

`DRUMSCRIBE_TRANSCRIBER=finetuned` 또는 runtime-config `transcription_checkpoint=finetuned`로 로컬 미세조정을 선택할 수 있다. `original` 한 설정으로 복귀한다. 가중치·필수 설정이 없으면 원본과 원본 후처리로 자동 복귀한다. 원본 강제와 실제 없는 가중치 경로 모두 실제 모델 채보가 원본 이벤트와 완전 일치했다. 모델 SHA·설정 SHA를 포함한 캐시 분리도 유지했다. 재구성·검증 명령은 [training/README](../../../training/README.md)에 있다. 사용자8000 서버를 재시작하지 않았다.

## 최종 게이트와 재현 범위

| 게이트 | 판정 | 측정 근거 |
|---|---|---|
| G1 | PASS | 71 tests, failures=0, errors=0, skipped=0 |
| G2 | PASS | 별도포트 5791 /health200; 사용자8000 PID25300 유지 |
| G3 | FAIL | micro .838113 < .85; 각 클래스/평균은 위 표 |
| G4 | PASS | micro .814542; 각 클래스≥.65, 평균 .821513 |
| G5 | PASS | 32곡/합계1235마디, 마디길이오류 0건; 공개28곡+실제4곡 |
| G6 | PASS | 실제모델 API drums/band/auto/auto_drums 4/4, MusicXML 및 재기보 raw불변 |
| G7 | PASS | 5개 악기 각≥.60, n≥30 |
| G8 | FAIL | 하이 .429448 / 미드 .434783 / 플로어 .729064 |
| R1 | PASS | 4곡 BPM오차±2% 이내 |
| R2 | PASS | 4곡 마디차±2/첫강박≤16분1칸 |
| R3 | FAIL | Shut downLv2 킥 .746114/햇 .586698 미달 |
| R6 | FAIL | 청록Lv2 crash .361702<.50 |
| F1 | PASS | 연주/세션/드러머/평가/반주 겹침 전부0; 사용자자료 미사용 |
| F2 | PASS | 고정 체크포인트 신선한 공개30입력+실제4곡 재채보: 원시 이벤트·전 수치 완전 일치. 아래 별도 학습재개 FAIL 유지 |
| F3 | PASS | 실모델 원본 강제/가중치부재 fallback 원본 이벤트 완전 일치 |

F2는 지시서의 **선택 체크포인트 평가재현** 범위에서 판정했다. 고정 stem을 재사용해 공개 전 입력과 실제4곡에서 예측 캐시 없이 새로 채보하고, 실제곡은 beat/기보도 다시 계산했다. 전 이벤트 및 집계 지표를 오차0으로 비교했다. 분리 모델을 포함한 전체 학습 궤적 재현을 주장하지 않는다. 최종 1회 평가는 완료된 뒤 별도 재현검사로만 다시 실행했으며, 선택은 바꾸지 않았다. [평가재현](../../verification/round-04-reproduction.json), [후속 명령/exit](../../verification/round-04-postflight.json).

**추가 학습재개 비트일치 검사 FAIL: 7/7 불일치, max절대차 0.002026960.** 750step에서 모델/AdamW/진행/Python·sampler·PyTorch·CUDA RNG를 복원했지만 다음 기록 손실이 일치하지 않았다. 원인 미확정이며 기대값·허용오차를 완화하지 않았다. 학습 중단복원 가능과 학습 비트단위 재현을 구분한다. [원래 FAIL 근거](../../verification/round-04-resume.json).

## 보호·라이선스·남은 우려/사용자 결정

- main/지시서/동결목록·정답/매칭·게이트/기존 테스트 기대값/프런트 보호 앵커를 유지했다. ROUND-05-PREP.md는 읽거나 수정·stage·commit하지 않았고 미추적 상태로 보존했다. 금지된 이후 회차 실곡 디렉터리는 사용하지 않았다. 사용자 PDF·영상은 읽기 전용·미커밋, 데이터·가중치·체크포인트 미커밋. 시스템 설정 변경 없음. [보호검사](../../verification/round-04-protections.json).
- 경로 탐색 범위 예외: 이전 및 이번 세션의 AGENTS 경로 검색이 실수로 C:/Project를 포함해 타 프로젝트 AGENTS 경로를 출력했다. 본문은 읽지 않았으며 이후 프로젝트 내용 탐색은 drumscribe로 한정했다. 따라서 외부프로젝트 경로 접근0/보호규칙 완전충족이라고 주장하지 않는다.
- E-GMD Google LLC CC BY4.0, ADT_STR 및 파생가중치 CC BY-SA4.0. STAR 학습1049744 CC BY-SA3.0, 780388/897307 CC BY-NC-SA3.0, 검증1420697 CC BY-NC3.0(원문 로컬 보존). 이번은 로컬 승인 실험이며 가중치 공개·배포 없음. NC/SA 조건을 포함한 공개·상용배포 권리 검토가 별도로 남는다.
- 내부검증의 높은 정확도가 실제곡 전체 개선을 보장하지 않았다. 내부 weak327개, 단일드러머 검증, 미지원음 clean-window 제외 분포, 실제곡 햇/크래시 회귀 및 라이드n0/탐n4 한계가 남는다. 이번 결과를 보고 모델/설정을 재선택하지 않았다.
- 사용자 결정: 기본 원본 유지 상태에서 미세조정을 선택 사용해 볼지, 실패한 정확도·재개 비트일치에 대해 다음 회차를 승인할지, 가중치 공개/상용 권리를 검토할지. 사용자8000 재시작 시점과 실제 iPhone/iPad/인쇄 수용검사는 사용자 몫이며 이번 자동검증과 구분한다.

## push한 커밋

아래는 이 최종 보고 커밋 직전까지의 ROUND-04 커밋이며 모두 같은 원격 브랜치로 push했다. 최종 문서·검증 앵커 커밋도 이어서 push한다.

```text
7e5e381 docs: preserve approved ROUND-04 finetuning instructions
8f25449 feat: freeze leakage-isolated official train split and Roland token adapter
d64151b feat: add detached resumable BF16 training with internal-only validation
2be455e feat: add durable training workflow and report measured smoke budget
75dc3f1 fix: guard Windows dedicated VRAM and preserve source-selection barriers
5791baa fix: exclude undocumented-note performances before training and freeze separate backing songs
ca9262f docs: freeze quality-filtered training scale and document per-song license limits
bb9540c feat: prepare internal-only policy comparison and reversible checkpoint selection
4647700 fix: audit all 43 train kit variants before admitting any performance
25cb644 fix: freeze complete supervised windows with undocumented-note contamination guards
d9d215d feat: detach training outside Windows Job and preserve resumable handoff evidence
714986a docs: hand off running ROUND-04 training and explicit pending final evaluation
ea21292 fix: verify clean training completion and align internal inference device
191af7c feat: prepare exact checkpoint replay and real-model fallback verification
29cc42b test: audit actual prepared inputs and confirm zero evaluation leakage
7f51d51 feat: serialize final product gates and preserve distinct replay verdicts
363c057 feat: freeze one internally selected checkpoint and postprocessing policy
51b7239 feat: register frozen fine-tuned checkpoint with original default
840e6a2 test: record frozen public gains and unchanged absolute gate failures
3c7c2b6 test: record real-song regressions and retain original by preregistered rule
```
