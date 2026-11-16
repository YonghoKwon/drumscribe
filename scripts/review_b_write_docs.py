"""Write Korean review documentation as UTF-8 without a PowerShell stdin pipe."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
result = ROOT/'docs/ai/results/ROUND-01.md'
original = result.read_text(encoding='utf-8').split('\n## REVIEW-B')[0]
review = '''
## REVIEW-B

### A. 독립 첫 리뷰와 수정

구현을 작성하지 않은 새 세션에서 `main..feat/round-01-pipeline` 전체 변경 범위를 검토했다. API·작업 큐·디코더·기보·프런트·평가·복원/설치 스크립트·테스트·문서와 고정 데이터/라이선스·vendor 범위를 확인했다. 대량 정답 JSON은 원 MIDI/hash 회귀 테스트로 검증하며 vendor 번들 자체의 재감사는 범위에 포함하지 않았다.

| 발견 | 수정 | 재검증 |
|---|---|---|
| 128 MiB 검사가 multipart 파싱/임시파일 생성 뒤에만 실행 | ASGI Content-Length/청크 본문 제한, multipart 임시파일 오류 정리 | 헤더·청크 초과 HTTP413, 파일별 기존 128 MiB 유지 |
| 무제한 분석 대기열로 LAN 사용자가 디스크/GPU 대기열을 소진 가능 | 업로드·대기·실행 합계 4개 예약, 오류/취소/종료 시 반환, 초과429 | 상한·예약 반환·동시 서로 다른 파일 실패 분리 |
| 외부 웹페이지의 multipart POST 및 임의 Host 허용 | 같은 출처 POST만 허용, localhost/사설IP Host만 허용 | 외부 Origin403·임의 DNS Host400 |
| ffmpeg 자동 형식 탐색에서 playlist/외부 자원 참조 가능 | file/pipe 프로토콜과 지원 컨테이너 whitelist | 실제 WAV/MP3 E2E·잘못된 WAV 거부 |
| 재시작 때 uploading 상태가 영구 잔류 | uploading도 interrupted failed 처리 | 코드 경로 확인 |

최종 `python -m pytest -q --basetemp=var/tmp/pytest-review-a-final`: **29 passed, 27.22s**. 실제 모델 WAV·밴드 MP3 업로드→MusicXML·보정 raw SHA 보존 포함. 601초 저용량 FLAC은 모델 호출 전에 실패하며 다음 잘못된 파일 작업도 정상 실패, 서버 생존. 기존 테스트 기대값·게이트·매칭은 변경하지 않았다. 새 API 제한 검증 4개와 긴 파일/겹친 작업 검증 1개를 추가했다.

README 그대로 `python -m backend.app`(기본 127.0.0.1:8000) 실행 후 실제 `/health` **HTTP200**, 확인 후 종료. [기동 증거](../../verification/review-b-health.json). [E2E 상세](../../verification/review-b-e2e-proof.json). README에 큐·요청·LAN 접속 제약을 추가했다.

완료 기준 1 서버 기동, 4 진행/오류, 5 재분석 없는 보정, 6 마디 길이, 7 한 명령 게이트 표, 8 사용자 접속 문서는 확인했다. 기준2/3의 API 경로는 이번 실제 E2E PASS이며 브라우저 표시는 선행 Chrome 증거를 검토했다(이번 직접 UI 재검증 아님). iPhone/iPad Safari 업로드·녹음·인쇄·방화벽/인증서 신뢰는 사용자 실기기 확인이 남아 있다. G1/G2/G5/G6 PASS, G3/G4/G7 기존 FAIL 유지.

잔여 우려: 로그인/사용자별 격리·디스크 할당량·자동 삭제 없음, 작업 ID를 아는 신뢰 LAN 사용자는 결과/보정 접근 가능. 요청 길이 제한은 전송 속도/동시 연결 제한을 대신하지 않으므로 공용 인터넷 노출 금지. 정적 기보 glyph 범례 fixture는 실제 채보 정확도를 검증하지 않는다. 새 환경 전체 재설치는 기존 drumscribe 환경 보호를 위해 미실행이며 잠금파일/준비 명령을 정적으로 검토했다. ADTOF 등 후속 조사 패키지는 주력 의존성을 교체하지 않는다.

A 기록의 첫 커밋에서 PowerShell→Python stdin 인코딩 때문에 추가한 한국어 문단이 물음표로 변했다. UTF-8 파일 기반 작성으로 바로잡았으며 보호 지시서와 선행 결과는 유지했다.
'''
result.write_text(original+'\n'+review, encoding='utf-8')
readme = ROOT/'README.md'
text = readme.read_text(encoding='utf-8')
text = text.replace('ADTOF는 사용하지 않았습니다.', 'ADTOF는 주력 파이프라인에 사용하지 않습니다. REVIEW-B 조사 비교에서는 ADTOF PyTorch 포트를 측정하며, 해당 코드·가중치는 CC BY-NC-SA 4.0 비상업 조건으로 취급합니다.')
text = text.replace('작업 파일의 자동 삭제 기능은 없습니다.', '동시에 업로드·대기·분석 중인 작업은 합계 4개까지이며 초과 요청은 HTTP 429로 거부합니다. 전체 요청 본문은 128 MiB + multipart 여유 64 KiB까지, 파일 자체는 128 MiB까지 허용합니다. 청크 전송에도 제한을 적용합니다. localhost 또는 사설 IP로 접속하며, 브라우저의 다른 출처에서 보내는 POST는 거부합니다. ffmpeg가 파일 내부의 외부 URL을 열 수 없도록 프로토콜·컨테이너를 제한합니다. 작업 파일의 자동 삭제 기능은 없습니다.')
text = text.replace('ROUND-01의 7단계 첫 리뷰, PR 생성, 병합은 이번 실행 범위 밖입니다.', 'ROUND-01의 7단계 첫 리뷰는 REVIEW-B에서 수행했습니다. PR 생성·병합은 하지 않습니다.')
readme.write_text(text, encoding='utf-8')
licenses = ROOT/'docs/licenses.md'
text = licenses.read_text(encoding='utf-8').split('\n\n### REVIEW-B')[0]
text = text.replace('ADTOF PyTorch 예비안은 아직 사용하지 않았다. 사용하게 되면 CC BY-NC-SA 4.0(비상업) 제약과 G7 FAIL을 README 및 결과 파일에 즉시 기록한다.', 'ADTOF PyTorch 예비안은 주력 파이프라인에 채택하지 않았다. REVIEW-B 측정 비교에만 사용하며 CC BY-NC-SA 4.0(비상업) 제약과 G7 미지원 FAIL을 README 및 결과 파일에 기록한다.')
text += '''

### REVIEW-B 측정 전용 ADTOF

[ADTOF 원 프로젝트](https://github.com/MZehren/ADTOF)는 CC BY-NC-SA 4.0이며 [PyTorch 포트](https://github.com/xavriley/ADTOF-pytorch/tree/85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9)의 번들 변환 가중치에도 비상업 제약을 적용한다. 포트 자체에 별도 LICENSE 파일이 없어 독립적인 더 넓은 코드 이용허락은 확인되지 않았다. 원저자 Zehren et al. 및 포트 작성자 xavriley를 표시하며, 이번에는 저장소 var/models 아래 측정에만 사용한다. 코드/가중치를 제품에 채택하거나 재배포하지 않는다. 소스 SHA·가중치 SHA256은 docs/verification/review-b-protocol.json에 고정한다. tau 0.4/0.6도 기존 ADT_STR과 같은 CC BY-SA 4.0, 기존 Hugging Face revision을 사용한다.
'''
licenses.write_text(text, encoding='utf-8')
