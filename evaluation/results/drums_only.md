# drums_only — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G3 overall | 20 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.584036 | ≥ 0.85 | FAIL |
| kick F1 | 0.732298 | ≥ 0.75 | FAIL |
| snare F1 | 0.530416 | ≥ 0.75 | FAIL |
| hat F1 | 0.501382 | ≥ 0.75 | FAIL |
| track mean F1 | 0.574039 | ≥ 0.80 | FAIL |
| detail crash | 0.348837; n=46 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail ride | 0.005814; n=686 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail open_hat | 0.528846; n=238 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail closed_hat | 0.430835; n=1550 | F1 ≥ 0.60; n ≥ 30 | FAIL |
| detail tom | 0.413502; n=165 | F1 ≥ 0.60; n ≥ 30 | FAIL |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.584036 | 0.646111 |
| track mean | 0.574039 | 0.616915 |
| per_class kick | 0.732298 | 0.760225 |
| per_class snare | 0.530416 | 0.665921 |
| per_class hat | 0.501382 | 0.538874 |
| detail crash | 0.348837 | 0.384615 |
| detail ride | 0.005814 | 0.006033 |
| detail open_hat | 0.528846 | 0.537897 |
| detail closed_hat | 0.430835 | 0.468882 |
| detail tom | 0.413502 | 0.424242 |
| individual_toms high_tom | 0.208333 | 0.215054 |
| individual_toms mid_tom | 0.303030 | 0.303030 |
| individual_toms floor_tom | 0.277778 | 0.285714 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
