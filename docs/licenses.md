# 코드·모델·데이터 라이선스

ROUND-01은 아래 공개 모델을 로컬에서 실행한다. 음원·가중치는 Git에 포함하지 않는다. 모델 가중치와 코드의 원문 라이선스가 이 요약보다 우선한다.

| 구성 | 코드 | 가중치 / 사용 조건 | 출처 |
|---|---|---|---|
| ADT_STR 1.0.0, setting-tau-0.8 | CC BY-SA 4.0 | CC BY-SA 4.0; 저자 Pierfrancesco 및 원 프로젝트 표시, 변경물 동일조건 공유. SHA와 파일 해시는 model-lock.json 참조 | https://github.com/pier-maker92/ADT_STR ; https://huggingface.co/Pierfrancesco/adt-str |
| Demucs 4.1.0, htdemucs | MIT | 공식 저장소에서 코드와 모델을 MIT로 배포 | https://github.com/adefossez/demucs |
| Beat This! 1.1.0, final0 | MIT | 공식 저장소의 사전학습 모델도 MIT | https://github.com/CPJKU/beat_this#license |
| music21 | BSD-3-Clause | 모델 없음 | https://github.com/cuthbertLab/music21 |
| OpenSheetMusicDisplay 2.3.0 | BSD-3-Clause | 모델 없음; 배포본과 라이선스를 frontend/vendor에 보존 | https://github.com/opensheetmusicdisplay/opensheetmusicdisplay |
| PyTorch / TorchAudio 2.8.0 | BSD 계열 | 모델 없음; 의존성 및 CUDA 런타임의 별도 라이선스 포함 | https://github.com/pytorch/pytorch ; https://github.com/pytorch/audio |
| ffmpeg (conda-forge) | 빌드 옵션에 따른 LGPL/GPL | 설치된 빌드의 `ffmpeg -L` 확인. 프로그램과 함께 재배포하지 않음 | https://ffmpeg.org/legal.html |
| E-GMD v1.0.0 | 해당 없음 | Google LLC, CC BY 4.0. Callender, Hawthorne, Engel (2020), Improving Perceptual Quality of Drum Transcription with the Expanded Groove MIDI Dataset | https://magenta.tensorflow.org/datasets/e-gmd |
| STAR Drums preview v1.0 | 코드 MIT, 개별 원문 확인 | 각 곡의 개별 라이선스 적용. 다운로드 안 LICENSE 파일을 보존하고 세트 manifest에 출처 기록 | https://zenodo.org/records/15690078 |

ADTOF PyTorch 예비안은 아직 사용하지 않았다. 사용하게 되면 CC BY-NC-SA 4.0(비상업) 제약과 G7 FAIL을 README 및 결과 파일에 즉시 기록한다.
