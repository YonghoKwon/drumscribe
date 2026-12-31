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
| GeneralUser GS 2.0.3 (합성 평가 전용) | GeneralUser GS License v2.0 | 음악 제작 허용. 원문에 포함 샘플 출처 일부의 불확실성이 명시됨. 가중치·샘플 재배포 안 함. 소스 SHA는 band_mix.json 참조 | https://github.com/mrbumpy409/GeneralUser-GS |
| FluidSynth 2.6.2 (합성 평가 전용) | LGPL-2.1 계열 및 동봉 제3자 라이선스 | 공식 Windows 포터블 배포본을 var/tools 안에서만 사용; 전역 설치 없음. 배포본의 LICENSE 파일 보존 | https://github.com/FluidSynth/fluidsynth/releases/tag/v2.6.2 |

밴드 합성 평가에는 STAR preview의 non-drum stem 4개를 순서대로 사용한다. ISMIR04 stem은 CC BY-NC-SA 1.0, Music Delta MUSDB stem은 CC BY-NC-SA 4.0, Jamendo stem은 동봉 개별 표의 해당 ID 조건을 따른다. 생성 음원도 해당 조건의 영향을 받으므로 Git에 배포하지 않는다. 코드·모델 자체의 라이선스와 평가 음원의 이용 조건은 별개다. 원문 표는 evaluation/datasets/band_synthetic/licenses/에 보존한다. FIX-A 세트에도 같은 조건을 적용하고 원문을 evaluation/datasets/band_synthetic_fix_a/licenses/에 함께 보존했다.

ADTOF PyTorch는 기본 파이프라인에서 꺼져 있다. ROUND-02는 설정으로 켤 수 있는 선택 결합 경로를 구현하고 비교했다. CC BY-NC-SA 4.0(비상업) 제약과 포트 코드의 이용허락 불확실성을 README 및 결과 파일에 기록한다.


### REVIEW-B 측정 전용 ADTOF

[ADTOF 원 프로젝트](https://github.com/MZehren/ADTOF)는 CC BY-NC-SA 4.0이며 [PyTorch 포트](https://github.com/xavriley/ADTOF-pytorch/tree/85c192e78f716ea0b111cc8a5ee4a8f6a3a4f8a9)의 번들 변환 가중치에도 비상업 제약을 적용한다. 포트 자체에 별도 LICENSE 파일이 없어 독립적인 더 넓은 코드 이용허락은 확인되지 않았다. 원저자 Zehren et al. 및 포트 작성자 xavriley를 표시한다. ROUND-02의 기본 경로는 ADTOF를 사용하지 않으며 명시적으로 켠 비상업 로컬 결합에만 사용한다. 코드/가중치는 재배포하지 않는다. 소스 SHA·가중치 SHA256은 docs/verification/review-b-protocol.json에 고정한다. tau 0.4/0.6도 기존 ADT_STR과 같은 CC BY-SA 4.0, 기존 Hugging Face revision을 사용한다.

ROUND-02의 로컬 참고 PDF 판독 도구 PyMuPDF 1.26.7은 전용 conda 환경의 고정 의존성에 기록했다. 참고 악보·영상과 모든 파생물은 로컬 `var/real/`에만 두며 배포·커밋하지 않는다.

### ROUND-07 PDF 가져오기

PyMuPDF는 AGPL-3.0/상용 이중 라이선스이므로 ROUND-07 구현은 사용하지 않는다. 기존 고정 파일의 항목은 과거 도구 재현용으로 유지한다. 이번 의존성은 pdfplumber 0.11.8(MIT), pdfminer.six 20251107(MIT), pypdfium2 5.14.0(Apache-2.0 또는 BSD-3-Clause; PDFium BSD 및 번들 제3자 고지 포함), pypdf 6.12.0(BSD-3-Clause), cryptography 50.0.2(Apache-2.0 또는 BSD-3-Clause)다.
출처: [pdfplumber](https://github.com/jsvine/pdfplumber), [pdfminer.six](https://github.com/pdfminer/pdfminer.six), [pypdfium2 라이선스와 의존성 고지](https://pypdfium2-team.github.io/pypdfium2/readme.html#licensing), [pypdf](https://github.com/py-pdf/pypdf), [cryptography](https://github.com/pyca/cryptography).
PDF 글리프 이름은 [W3C SMuFL 메타데이터](https://github.com/w3c/smufl/blob/gh-pages/metadata/glyphnames.json)의 공개 codepoint 정의를 참고했다. 실제 글꼴·사용자 PDF 글리프·음원은 저장소에 넣지 않는다. 테스트 PDF와 Type3 글리프 도형은 scripts/round07_fixture.py에서 직접 만든다. 외부 글꼴 파일을 포함하지 않는다.

ROUND-07에서 기존 conda FFmpeg 9.0.2의 `-L` 출력을 확인했다. `--enable-gpl --enable-version3` 빌드로 GPL-3.0-or-later다. 정밀 점검·기존 E2E 실행 전에 즉시 보고했다. 실행 파일은 새로 설치하거나 재배포하지 않았다. 실시간 브라우저 엔진은 자체 JavaScript(Web Audio API)이며 외부 런타임 패키지를 추가하지 않는다. Node.js v22.15.0은 기존 설치를 테스트 실행에 사용한다(MIT 및 내장 제3자 고지).

### ROUND-11 윤곽선 PDF

새 패키지 설치 없음. 기존 fontTools 4.68.0(MIT), NumPy(BSD), SciPy(BSD), pdfminer/pdfplumber(MIT), pypdf(BSD), pypdfium2(Apache/BSD), Pillow(MIT-CMU)를 사용한다. 저장소의 `backend/app/scores/data/outline-glyphs.json`은 **OFL-1.1** Bravura·BravuraText·Edwin·[Tinos 4스타일](https://github.com/googlefonts/tinos/blob/main/OFL.txt)에서 만든 글리프 경로 사전이며, 인접 OFL 원문을 함께 배포한다. 폰트 전체 파일이나 사용자 악보는 포함하지 않는다. 다운로드 URL과 원본 폰트 SHA256은 사전에 들어 있다. 다이아몬드의 면적/볼록성 규칙은 자체 기하 코드다.

원본 PDF 내 MScore는 GPLv3+ 글꼴 예외([원문](https://github.com/musescore/MuseScore/blob/v3.6.2/fonts/mscore/mscore.sfd)), FreeSerif는 GPLv3+ 글꼴 예외(내장 name table 13), Gulim은 Microsoft 문서용 포함 글꼴이다. 사용 전에 보고했으며 원본을 읽어 `var/`의 개인 시험 PDF로 변환하는 데만 사용한다. 이 글꼴의 경로·사전·파일은 저장소에 재배포하지 않는다. 기존 FFmpeg GPL 빌드의 전체 테스트 사용도 사전 보고했다. PyMuPDF/AGPL은 사용하지 않는다.

### ROUND-W1 웹 버전에서 재배포하는 것

`web/build.py`가 만든 사이트에는 아래 파일이 들어가고, 원문은 사이트의 `licenses.html`에 모두 싣는다. 주소와 SHA256은 `web/lock.json`에 있다.

- 실행 환경: Pyodide 314.0.8(MPL-2.0), CPython 3.14.2(PSF-2.0), Emscripten 5.0.3(MIT 또는 NCSA), musl(MIT)
- 패키지: NumPy 2.4.6, SciPy 1.18.0(BSD-3-Clause와 번들 고지, 시험 파일과 헤더를 뺌), OpenBLAS와 LAPACK(BSD-3-Clause), pdfplumber 0.11.8, pdfminer.six 20251107, charset-normalizer 3.5.2, fontTools 4.68.0(MIT)
- 악보 그리기: OpenSheetMusicDisplay 2.3.0(BSD-3-Clause)과 그 안의 VexFlow, JSZip, loglevel, typescript-collections(MIT)
- 글자 모양 자료: Bravura, Bravura Text, Edwin, Tinos의 윤곽(OFL-1.1). 글꼴 파일은 넣지 않는다.

음원, 모델, FFmpeg, pypdfium2, Pillow, cryptography, pypdf는 들어가지 않는다. 이 저장소에서 직접 만든 코드와 문서는 MIT(`LICENSE`)이고, 적용되지 않는 파일은 `THIRD_PARTY_NOTICES.md`에 적었다.
