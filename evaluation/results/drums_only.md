# drums_only — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G3 overall | 20 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.839072 | ≥ 0.85 | FAIL |
| kick F1 | 0.901357 | ≥ 0.75 | PASS |
| snare F1 | 0.842661 | ≥ 0.75 | PASS |
| hat F1 | 0.798088 | ≥ 0.75 | PASS |
| track mean F1 | 0.833831 | ≥ 0.80 | PASS |
| detail crash | 0.446281; n=46 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail ride | 0.927757; n=686 | F1 ≥ 0.60; n ≥ 30 | PASS |
| detail open_hat | 0.735010; n=238 | F1 ≥ 0.60; n ≥ 30 | PASS |
| detail closed_hat | 0.724092; n=1550 | F1 ≥ 0.60; n ≥ 30 | PASS |
| detail tom | 0.907348; n=165 | F1 ≥ 0.60; n ≥ 30 | PASS |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.839072 | 0.834273 |
| track mean | 0.833831 | 0.824327 |
| per_class kick | 0.901357 | 0.911628 |
| per_class snare | 0.842661 | 0.807512 |
| per_class hat | 0.798088 | 0.801067 |
| detail crash | 0.446281 | 0.477876 |
| detail ride | 0.927757 | 0.925581 |
| detail open_hat | 0.735010 | 0.741176 |
| detail closed_hat | 0.724092 | 0.712571 |
| detail tom | 0.907348 | 0.918567 |
| individual_toms high_tom | 0.386555 | 0.396552 |
| individual_toms mid_tom | 0.259259 | 0.259259 |
| individual_toms floor_tom | 0.685714 | 0.700730 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
