# ROUND-04 미세조정 실험 (진행 중)

최종 결과가 아니다. A 시험 학습 완료, B 데이터 준비/본 학습 진행, C 동결 평가·실제 곡 비교·적용은 아직 미실행이다. 기본 모델은 원본 tau-0.8이다. 브랜치 `feat/round-04-finetune`, main 기준 `6368efc`, PR/merge 없음.

- 누출 차단: 기존/과거 manifest7개에 포함된31개 performance ID를 제외한다. 모든 키트 렌더링·조각에 동일한 performance ID 제외를 적용한다. 공식 train만 사용하며 내부 검증은 drummer3 전체 분리. 최초 train1833 recordings/20.006247h, validation63/0.505187h를 `8f25449`로 고정했다. 전체 원본 MIDI 감사에서 [공식 Roland 표](https://magenta.tensorflow.org/datasets/groove#drum-mapping)/FIX-A에 없는39·54·56을 발견해 본 학습을 차단했다. 해당142개 연주 전체·모든키트를 제외하고, 이미 감사한 정상 연주에서 같은 해시순으로 다시20시간을 채웠다. 수정 목록을 본 학습 전 `5791baa`로 고정·푸시했다: train2661/20.029079h, validation64/0.507677h. 개별 타격을 삭제하거나 GM 의미를 추정하지 않았다. 연주·세션·드러머 겹침0, 사용자 PDF/영상/파생물 미사용.
- 최초 E-GMD source4,441,763,145 압축bytes(성공Range응답4,690,275,657bytes/원본저장6,520,164,051bytes)를 받은 뒤 품질 제외에 따른 보충 다운로드 중이다. 다운로드 경로 `evaluation/datasets/finetune/`만 사용한다. 시작 C: 여유705,397,665,792bytes. 다운로드 무결성 SHA/ZIP CRC는 로컬 integrity.json에 기록한다. 반주는 기존 STAR preview의 평가4곡을 모두 제외하고 같은 공개 STAR 전체 출처의 별도4곡을 확보했다: 학습1049744/780388/897307, 내부검증1420697, 곡중복0. 성공Range응답32,290,936bytes; 181GB 전체 아카이브는 받지 않았다.
- 공식 학습 코드와 pinned checkpoint(`docs/model-lock.json`)를 확인했다. 원래 Linux/Lakh 경로 대신 E-GMD loader와 명시적 Roland→26 reduced-pitch 토큰 변환을 쓴다. ride bell은 모델의 별도 출력 미지원이어서 ride로 병합하고 그 한계를 유지한다. 세기1을 포함한 모든 타격·velocity 보존, MIDI→평가label→학습token→decode 왕복, 미지원음 fail-closed 및 전체연주 제외를 검증했다: 새 테스트4 passed.
- 100 optimizer-step smoke(batch1, gradient accumulation4, BF16, LR1e-5): 처음10 제외 평균0.109478527초/step; PyTorch 최대reserved1,621,098,496bytes / allocated1,418,029,056bytes. 평균손실2.585306→1.561493; 시험부분집합 내부 NLL2.075927→1.399188. 첫8개 train/validation 녹음만 사용한 실행성 측정이며 본 학습 결과가 아니다. WDDM 프로세스별 VRAM은 nvidia-smi에서 N/A, PyTorch 실측을 총 VRAM으로 주장하지 않는다.
- 본 학습 계획: 학습29,204개2.56초 chunks, weighted replacement21,903 optimizer steps(누적4, 3epoch상당), 약한 타격/ride/openHH/탐 포함 시 표본 가중. smoke 속도 기준 optimizer0.666086h; source I/O·전체 내부 검증·stem 준비는 별도. 본 데이터100steps에서 다시 예측하고24h 초과면 승인 규칙대로 축소·즉시 보고한다. 원본에서 시작하며 smoke 가중치는 재사용하지 않는다.
- 분리 프로세스·로그·원자적250step checkpoints·RNG/optimizer 재개·15분 자동 진행표 갱신을 구현했다. 재개 명령과 C의 순서·고정 장벽은 [training/README.md](../../../training/README.md)에 있다.
- 라이선스: [E-GMD 공식](https://magenta.tensorflow.org/datasets/e-gmd) Google LLC CC BY4.0; [ADT_STR 공식](https://github.com/pier-maker92/ADT_STR) CC BY-SA4.0, 미세조정 파생 가중치도 동일조건. [STAR 원문](https://zenodo.org/records/15690078) 개별 반주곡 라이선스는 로컬에 보존하고 준비 결과에 명시한다.
- STAR 원문 개별 조건: 학습1049744 CC BY-SA3.0, 780388/897307 CC BY-NC-SA3.0; 내부검증1420697 CC BY-NC3.0. 로컬 실험용이며 데이터·가중치는 공개/커밋하지 않는다. ADT_STR의CC BY-SA4.0 조건만으로 반주의 별도 권리까지 해소한다고 주장하지 않는다. 가중치 공개·상용배포 전 NC/SA 조건 검토가 남는다.

| 항목 | 원본 | 미세조정 | 상태 |
|---|---|---|---|
| 내부 검증 전체 | 미측정 | 학습 대기 | smoke부분집합과 구분 |
| G1/G2/G5/G6 | ROUND-03 결과 유지, 이번 검증 전 | 미검증 | N/A |
| G3/G4/G7/G8 | 이번 원본 재측정 전 | 미측정 | C에서 마지막1회, 아직 열지 않음 |
| 실제4곡 R1/R2/R3/R6 | 이번 원본 재측정 전 | 미측정 | C에서 마지막1회, 아직 열지 않음 |
| 세기구간별 재현율 | 미측정 | 미측정 | 약한 타격 제외 없음 |
| F1 누출 | 목록검사 overlap0 | 실행 데이터 최종 검사 전 | 준비 검사PASS, 최종 게이트미검증 |
| F2 재현 | 설정·seed·목록커밋 | 체크포인트선정 전 | 미검증 |
| F3 되돌리기 | 기본 원본 유지 | 선택설정 구현 전 | 미검증 |
| 기본 적용 | 원본 | 적용 안 함 | C의 사전 고정 규칙 판정 전 |

남은 일: B 완료→내부 검증8후처리 조합 비교→checkpoint1개/SHA/설정 커밋고정→C 최종평가1회→제품 선택/fallback/cache 및 전체검증→최종수치 보고. 사용자 결정은 학습과 최종 게이트 결과가 나온 뒤 기록한다. 평가 수치로 재선택하거나 기준을 낮추지 않는다.

보호 범위 예외 이력: 초기 AGENTS 경로 탐색 명령이 실수로 `C:/Project` 전체에서 실행되어 다른 프로젝트의AGENTS 파일경로2개가 출력되었다. 해당 파일 본문은 열지 않았고 이후 탐색은 drumscribe 내부로 한정했다. 저장소 밖 프로젝트를 읽지 말라는 규칙에 대한 제한적인 경로 열람 위반으로 기록하며, "외부 프로젝트 접근0"으로 주장하지 않는다. 시스템 설정 변경은 없다. 외부에서 새로 생성된 `docs/ai/instructions/ROUND-05-PREP.md`는 변경·스테이징하지 않았다.
