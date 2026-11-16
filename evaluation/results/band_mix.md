# band_mix — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | PASS |
| micro-F1 | 0.818457 | ≥ 0.75 | PASS |
| kick F1 | 0.881463 | ≥ 0.65 | PASS |
| snare F1 | 0.798082 | ≥ 0.65 | PASS |
| hat F1 | 0.798911 | ≥ 0.65 | PASS |
| track mean F1 | 0.826603 | ≥ 0.70 | PASS |
| detail crash | 0.617021; n=36 | not gated for band_mix | REPORT ONLY |
| detail ride | 0.749117; n=668 | not gated for band_mix | REPORT ONLY |
| detail open_hat | 0.555985; n=108 | not gated for band_mix | REPORT ONLY |
| detail closed_hat | 0.765060; n=1069 | not gated for band_mix | REPORT ONLY |
| detail tom | 0.781818; n=118 | not gated for band_mix | REPORT ONLY |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.818457 | 0.816528 |
| track mean | 0.826603 | 0.819603 |
| per_class kick | 0.881463 | 0.884183 |
| per_class snare | 0.798082 | 0.825059 |
| per_class hat | 0.798911 | 0.772965 |
| detail crash | 0.617021 | 0.617021 |
| detail ride | 0.749117 | 0.750903 |
| detail open_hat | 0.555985 | 0.569170 |
| detail closed_hat | 0.765060 | 0.714761 |
| detail tom | 0.781818 | 0.803738 |
| individual_toms high_tom | 0.577320 | 0.595745 |
| individual_toms mid_tom | 0.000000 | 0.000000 |
| individual_toms floor_tom | 0.604167 | 0.623656 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
