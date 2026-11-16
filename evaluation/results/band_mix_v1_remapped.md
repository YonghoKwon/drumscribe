# band_mix_v1_remapped — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.522824 | ≥ 0.75 | FAIL |
| kick F1 | 0.629834 | ≥ 0.65 | FAIL |
| snare F1 | 0.669183 | ≥ 0.65 | PASS |
| hat F1 | 0.224536 | ≥ 0.65 | FAIL |
| track mean F1 | 0.551399 | ≥ 0.70 | FAIL |
| detail crash | 0.671533; n=64 | not gated for band_mix | REPORT ONLY |
| detail ride | 0.290196; n=430 | not gated for band_mix | REPORT ONLY |
| detail open_hat | 0.064516; n=137 | not gated for band_mix | REPORT ONLY |
| detail closed_hat | 0.194757; n=1052 | not gated for band_mix | REPORT ONLY |
| detail tom | 0.689655; n=959 | not gated for band_mix | REPORT ONLY |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.522824 | 0.572113 |
| track mean | 0.551399 | 0.594857 |
| per_class kick | 0.629834 | 0.705695 |
| per_class snare | 0.669183 | 0.748420 |
| per_class hat | 0.224536 | 0.238925 |
| detail crash | 0.671533 | 0.676471 |
| detail ride | 0.290196 | 0.305155 |
| detail open_hat | 0.064516 | 0.068493 |
| detail closed_hat | 0.194757 | 0.211966 |
| detail tom | 0.689655 | 0.692308 |
| individual_toms high_tom | 0.222222 | 0.223602 |
| individual_toms mid_tom | 0.126316 | 0.126984 |
| individual_toms floor_tom | 0.316498 | 0.316027 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
