# band_mix — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.650034 | ≥ 0.75 | FAIL |
| kick F1 | 0.755198 | ≥ 0.65 | PASS |
| snare F1 | 0.670157 | ≥ 0.65 | PASS |
| hat F1 | 0.570379 | ≥ 0.65 | FAIL |
| track mean F1 | 0.670905 | ≥ 0.70 | FAIL |
| detail crash | 0.595745; n=36 | not gated for band_mix | REPORT ONLY |
| detail ride | 0.043478; n=668 | not gated for band_mix | REPORT ONLY |
| detail open_hat | 0.402439; n=108 | not gated for band_mix | REPORT ONLY |
| detail closed_hat | 0.527496; n=1069 | not gated for band_mix | REPORT ONLY |
| detail tom | 0.666667; n=118 | not gated for band_mix | REPORT ONLY |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.650034 | 0.707008 |
| track mean | 0.670905 | 0.737774 |
| per_class kick | 0.755198 | 0.765537 |
| per_class snare | 0.670157 | 0.772577 |
| per_class hat | 0.570379 | 0.623744 |
| detail crash | 0.595745 | 0.595745 |
| detail ride | 0.043478 | 0.045045 |
| detail open_hat | 0.402439 | 0.405063 |
| detail closed_hat | 0.527496 | 0.578728 |
| detail tom | 0.666667 | 0.688525 |
| individual_toms high_tom | 0.036364 | 0.038462 |
| individual_toms mid_tom | 0.153846 | 0.153846 |
| individual_toms floor_tom | 0.537037 | 0.552381 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
