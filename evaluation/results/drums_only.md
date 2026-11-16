# drums_only — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G3 overall | 20 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.754614 | ≥ 0.85 | FAIL |
| kick F1 | 0.873455 | ≥ 0.75 | PASS |
| snare F1 | 0.740581 | ≥ 0.75 | FAIL |
| hat F1 | 0.688899 | ≥ 0.75 | FAIL |
| track mean F1 | 0.741478 | ≥ 0.80 | FAIL |
| detail crash | 0.446281; n=46 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail ride | 0.279755; n=686 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail open_hat | 0.588235; n=238 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail closed_hat | 0.597586; n=1550 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail tom | 0.635714; n=165 | F1 ≥ 0.60; n ≥ 30 | PASS |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.754614 | 0.777197 |
| track mean | 0.741478 | 0.746117 |
| per_class kick | 0.873455 | 0.881291 |
| per_class snare | 0.740581 | 0.769768 |
| per_class hat | 0.688899 | 0.715364 |
| detail crash | 0.446281 | 0.477876 |
| detail ride | 0.279755 | 0.288608 |
| detail open_hat | 0.588235 | 0.597345 |
| detail closed_hat | 0.597586 | 0.620819 |
| detail tom | 0.635714 | 0.649635 |
| individual_toms high_tom | 0.042553 | 0.043956 |
| individual_toms mid_tom | 0.280000 | 0.280000 |
| individual_toms floor_tom | 0.455882 | 0.466165 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
