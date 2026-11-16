# drums_only_v1_remapped — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G3 overall | 20 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.610042 | ≥ 0.85 | FAIL |
| kick F1 | 0.787554 | ≥ 0.75 | PASS |
| snare F1 | 0.597730 | ≥ 0.75 | FAIL |
| hat F1 | 0.461848 | ≥ 0.75 | FAIL |
| track mean F1 | 0.601503 | ≥ 0.80 | FAIL |
| detail crash | 0.127660; n=110 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail ride | 0.039526; n=495 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail open_hat | 0.468750; n=718 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail closed_hat | 0.456442; n=2386 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail tom | 0.638462; n=1115 | F1 ≥ 0.60; n ≥ 30 | PASS |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.610042 | 0.661549 |
| track mean | 0.601503 | 0.634277 |
| per_class kick | 0.787554 | 0.843974 |
| per_class snare | 0.597730 | 0.680451 |
| per_class hat | 0.461848 | 0.487564 |
| detail crash | 0.127660 | 0.151899 |
| detail ride | 0.039526 | 0.042553 |
| detail open_hat | 0.468750 | 0.473538 |
| detail closed_hat | 0.456442 | 0.487367 |
| detail tom | 0.638462 | 0.641634 |
| individual_toms high_tom | 0.204593 | 0.205451 |
| individual_toms mid_tom | 0.380634 | 0.381910 |
| individual_toms floor_tom | 0.509434 | 0.512890 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
