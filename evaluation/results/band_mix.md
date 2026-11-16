# band_mix — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.737640 | ≥ 0.75 | FAIL |
| kick F1 | 0.836474 | ≥ 0.65 | PASS |
| snare F1 | 0.723308 | ≥ 0.65 | PASS |
| hat F1 | 0.694122 | ≥ 0.65 | PASS |
| track mean F1 | 0.748477 | ≥ 0.70 | PASS |
| detail crash | 0.617021; n=36 | not gated for band_mix | REPORT ONLY |
| detail ride | 0.052326; n=668 | not gated for band_mix | REPORT ONLY |
| detail open_hat | 0.400000; n=108 | not gated for band_mix | REPORT ONLY |
| detail closed_hat | 0.602301; n=1069 | not gated for band_mix | REPORT ONLY |
| detail tom | 0.633880; n=118 | not gated for band_mix | REPORT ONLY |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.737640 | 0.753916 |
| track mean | 0.748477 | 0.773572 |
| per_class kick | 0.836474 | 0.833121 |
| per_class snare | 0.723308 | 0.754425 |
| per_class hat | 0.694122 | 0.708364 |
| detail crash | 0.617021 | 0.617021 |
| detail ride | 0.052326 | 0.054217 |
| detail open_hat | 0.400000 | 0.415094 |
| detail closed_hat | 0.602301 | 0.609626 |
| detail tom | 0.633880 | 0.655367 |
| individual_toms high_tom | 0.405405 | 0.422535 |
| individual_toms mid_tom | 0.411765 | 0.411765 |
| individual_toms floor_tom | 0.480000 | 0.500000 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
