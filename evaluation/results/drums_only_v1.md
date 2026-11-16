# drums_only_v1 — raw onset evaluation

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

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.543470 | 0.592166 |
| track mean | 0.555276 | 0.587964 |
| per_class kick | 0.787554 | 0.843974 |
| per_class snare | 0.597730 | 0.680451 |
| per_class hat | 0.147174 | 0.151568 |
| detail crash | 0.000000 | 0.000000 |
| detail ride | 0.039526 | 0.042553 |
| detail open_hat | 0.000000 | 0.000000 |
| detail closed_hat | 0.100211 | 0.104526 |
| detail tom | 0.623229 | 0.625355 |
| individual_toms high_tom | 0.188034 | 0.188841 |
| individual_toms mid_tom | 0.291729 | 0.293051 |
| individual_toms floor_tom | 0.429561 | 0.430556 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
