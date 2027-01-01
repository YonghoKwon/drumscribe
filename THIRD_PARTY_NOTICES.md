# MIT가 적용되지 않는 것 / Third-party material

The [MIT License](LICENSE) covers the original code and documentation of this repository. It does **not** cover the third-party material below, which stays under its own terms.

[MIT 라이선스](LICENSE)는 이 저장소에서 직접 만든 코드와 문서에 적용합니다. 아래의 제3자 자료에는 적용하지 않으며, 각각 원래 조건을 따릅니다.

## 저장소에 들어 있는 것 / Included in this repository

| 파일 / Files | 라이선스 / License | 저작자와 출처 / Author and source |
|---|---|---|
| `backend/app/pipeline/adt_decode.py` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Pierfrancesco 및 ADT_STR 프로젝트, [ADT_STR 1.0.0](https://github.com/pier-maker92/ADT_STR). 캐시를 쓰는 점진적 추론으로 고쳤습니다(adapted). 고친 파일 전체가 같은 조건을 따릅니다. |
| `backend/app/scores/fonts/*.otf`, `*.ttf` | OFL-1.1 | Bravura(Steinberg), Leland(MuseScore), Tinos(The Tinos Project Authors). 원문은 같은 폴더의 `*-OFL.txt`, 주소는 `sources.json` |
| `backend/app/scores/data/outline-glyphs.json` | OFL-1.1 | Bravura, Bravura Text, Edwin, Tinos에서 뽑은 글자 윤곽. 원문은 같은 폴더의 `*-OFL.txt` |
| `frontend/vendor/opensheetmusicdisplay.min.js` | BSD-3-Clause | PhonicScore, [OpenSheetMusicDisplay 2.3.0](https://github.com/opensheetmusicdisplay/opensheetmusicdisplay). 원문은 `frontend/vendor/OSMD-LICENSE.txt`. 안에 든 VexFlow, JSZip, loglevel, typescript-collections는 MIT |
| `evaluation/datasets/egmd/`, 그리고 `evaluation/`, `training/`, `docs/`의 목록과 결과 중 E-GMD에서 온 정답·곡 정보 | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | Google LLC, [E-GMD v1.0.0](https://magenta.tensorflow.org/datasets/e-gmd). Callender, Hawthorne, Engel (2020), *Improving Perceptual Quality of Drum Transcription with the Expanded Groove MIDI Dataset*. MIDI를 JSON 타격 목록으로 바꾸고 일부만 골랐습니다(adapted). |
| `evaluation/datasets/band_synthetic*/licenses/` | 각 원문 | [STAR Drums](https://zenodo.org/records/15690078)의 라이선스 원문 사본. 반주 음원은 넣지 않았습니다. |

## 들어 있지 않지만 함께 쓰는 것 / Not included, used at run time

모델, 음원, 패키지는 저장소에 없습니다. 따로 내려받으면 각자의 조건을 따르며, 이 저장소의 MIT가 그 조건을 바꾸지 않습니다. 특히:

- **ADT_STR 코드와 가중치:** CC BY-SA 4.0
- **ADTOF(기본 꺼짐):** CC BY-NC-SA 4.0, **비상업용**. PyTorch 포트에는 별도의 이용 허락이 확인되지 않았습니다.
- **STAR Drums 반주:** 곡마다 다르며 비상업 조건이 있습니다.
- **PyMuPDF(옛 평가 도구에서만 사용):** AGPL-3.0 또는 상용
- **FFmpeg(conda 빌드), pedalboard:** GPL-3.0. 프로그램과 묶어 배포하려면 조건을 따로 확인해야 합니다.

공개 웹에 들어가는 부품의 원문은 [사이트의 라이선스 페이지](https://yonghokwon.github.io/drumscribe/licenses.html)에 있습니다. 전체 기록은 [docs/licenses.md](docs/licenses.md)에 있습니다.

외부 에이전트 스킬(`.agents/skills`)의 출처와 라이선스는 [.agents/skills/SOURCES.md](.agents/skills/SOURCES.md)에 있습니다.
