"""Score and playing for scripts/round_b1_browser.mjs, all synthesised here."""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'tests'))
from scripts.round_b1_eval import SR, groove, kit  # noqa: E402
from test_score_take import make, perform  # noqa: E402

OUT = ROOT / 'var/qa/round-b1'
score = make(seed=3, meters=[16] * 16)
folder = OUT / 'server/jobs' / ('b1' * 16)
folder.mkdir(parents=True, exist_ok=True)
(folder / 'state.json').write_text(json.dumps({'id': 'b1' * 16, 'status': 'done', 'title': '시험곡 열여섯 마디',
                                               'bpm': 100, 'created_at': '2026-12-23', 'updated_at': '2026-12-23'}),
                                   encoding='utf-8')
(folder / 'events.json').write_text(json.dumps(score), encoding='utf-8')
(folder / 'score.musicxml').write_text('<score-partwise><part/></score-partwise>', encoding='utf-8')
# Two counted hats, then all sixteen bars with bars 9-12 seven percent fast.
played = [{**b, 'bpm': 107} if 8 <= i < 12 else b for i, b in enumerate(score['notation']['bars'])]
audio = perform({'events': score['events'], 'notation': {**score['notation'], 'bars': played}},
                lead=2.7, extra=[(1.5, 'hat'), (2.1, 'hat')])
sf.write(OUT / 'take-score.wav', audio, SR, subtype='PCM_16')
beats = np.arange(81) * .6 + 1.5
sf.write(OUT / 'take-plain.wav', kit(groove(beats, jitter=.008)), SR, subtype='PCM_16')
sf.write(OUT / 'take-short.wav', kit(groove(beats[:8])), SR, subtype='PCM_16')
