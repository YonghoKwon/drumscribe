# drums_only — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G3 overall | 20 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.543470 | ≥ 0.85 | FAIL |
| kick F1 | 0.787554 | ≥ 0.75 | PASS |
| snare F1 | 0.597730 | ≥ 0.75 | FAIL |
| hat F1 | 0.147174 | ≥ 0.75 | FAIL |
| track mean F1 | 0.555276 | ≥ 0.80 | FAIL |
| detail crash | 0.000000; n=30 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail ride | 0.039526; n=495 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail open_hat | 0.000000; n=51 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail closed_hat | 0.100211; n=927 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail tom | 0.623229; n=1060 | F1 ≥ 0.60; n ≥ 30 | PASS |

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
