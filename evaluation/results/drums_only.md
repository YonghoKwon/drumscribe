# drums_only — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G3 overall | 20 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.694426 | ≥ 0.85 | FAIL |
| kick F1 | 0.815350 | ≥ 0.75 | PASS |
| snare F1 | 0.654098 | ≥ 0.75 | FAIL |
| hat F1 | 0.638939 | ≥ 0.75 | FAIL |
| track mean F1 | 0.703460 | ≥ 0.80 | FAIL |
| detail crash | 0.413793; n=46 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail ride | 0.259446; n=686 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail open_hat | 0.526559; n=238 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail closed_hat | 0.566782; n=1550 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail tom | 0.666667; n=165 | F1 ≥ 0.60; n ≥ 30 | PASS |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.694426 | 0.736339 |
| track mean | 0.703460 | 0.730050 |
| per_class kick | 0.815350 | 0.830584 |
| per_class snare | 0.654098 | 0.725369 |
| per_class hat | 0.638939 | 0.677293 |
| detail crash | 0.413793 | 0.444444 |
| detail ride | 0.259446 | 0.267880 |
| detail open_hat | 0.526559 | 0.535211 |
| detail closed_hat | 0.566782 | 0.604012 |
| detail tom | 0.666667 | 0.680412 |
| individual_toms high_tom | 0.127660 | 0.131868 |
| individual_toms mid_tom | 0.378378 | 0.378378 |
| individual_toms floor_tom | 0.554217 | 0.564417 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
