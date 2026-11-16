# band_mix — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.618014 | ≥ 0.75 | FAIL |
| kick F1 | 0.732143 | ≥ 0.65 | PASS |
| snare F1 | 0.656811 | ≥ 0.65 | PASS |
| hat F1 | 0.512346 | ≥ 0.65 | FAIL |
| track mean F1 | 0.625509 | ≥ 0.70 | FAIL |
| detail crash | 0.674419; n=36 | not gated for band_mix | REPORT ONLY |
| detail ride | 0.029412; n=668 | not gated for band_mix | REPORT ONLY |
| detail open_hat | 0.404908; n=108 | not gated for band_mix | REPORT ONLY |
| detail closed_hat | 0.474676; n=1069 | not gated for band_mix | REPORT ONLY |
| detail tom | 0.645503; n=118 | not gated for band_mix | REPORT ONLY |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.618014 | 0.682348 |
| track mean | 0.625509 | 0.697489 |
| per_class kick | 0.732143 | 0.750181 |
| per_class snare | 0.656811 | 0.771486 |
| per_class hat | 0.512346 | 0.569008 |
| detail crash | 0.674419 | 0.674419 |
| detail ride | 0.029412 | 0.030488 |
| detail open_hat | 0.404908 | 0.407643 |
| detail closed_hat | 0.474676 | 0.530504 |
| detail tom | 0.645503 | 0.666667 |
| individual_toms high_tom | 0.103448 | 0.109091 |
| individual_toms mid_tom | 0.166667 | 0.166667 |
| individual_toms floor_tom | 0.542056 | 0.557692 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
