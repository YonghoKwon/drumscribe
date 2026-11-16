# band_mix — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.561123 | ≥ 0.75 | FAIL |
| kick F1 | 0.629834 | ≥ 0.65 | FAIL |
| snare F1 | 0.669183 | ≥ 0.65 | PASS |
| hat F1 | 0.284693 | ≥ 0.65 | FAIL |
| track mean F1 | 0.631580 | ≥ 0.70 | FAIL |
| G7 crash | 0.000000; n=1 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| G7 ride | 0.290196; n=430 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| G7 open_hat | 0.163934; n=43 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| G7 closed_hat | 0.269188; n=616 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| G7 tom | 0.712435; n=908 | F1 ≥ 0.60; n ≥ 30 | PASS |

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
