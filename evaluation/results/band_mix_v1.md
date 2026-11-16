# band_mix_v1 — raw onset evaluation

| Gate / metric | Measured | Required | Result |
|---|---:|---:|---|
| G4 overall | 8 tracks | coverage + all thresholds | FAIL |
| micro-F1 | 0.561123 | ≥ 0.75 | FAIL |
| kick F1 | 0.629834 | ≥ 0.65 | FAIL |
| snare F1 | 0.669183 | ≥ 0.65 | PASS |
| hat F1 | 0.284693 | ≥ 0.65 | FAIL |
| track mean F1 | 0.631580 | ≥ 0.70 | FAIL |
| detail crash | 0.000000; n=1 | not gated for band_mix | REPORT ONLY |
| detail ride | 0.290196; n=430 | not gated for band_mix | REPORT ONLY |
| detail open_hat | 0.163934; n=43 | not gated for band_mix | REPORT ONLY |
| detail closed_hat | 0.269188; n=616 | not gated for band_mix | REPORT ONLY |
| detail tom | 0.712435; n=908 | not gated for band_mix | REPORT ONLY |

| Metric | All reference hits F1 | Reference velocity >=32 F1 (informational) |
|---|---:|---:|
| micro | 0.561123 | 0.621579 |
| track mean | 0.631580 | 0.695745 |
| per_class kick | 0.629834 | 0.705695 |
| per_class snare | 0.669183 | 0.748420 |
| per_class hat | 0.284693 | 0.312458 |
| detail crash | 0.000000 | 0.000000 |
| detail ride | 0.290196 | 0.305155 |
| detail open_hat | 0.163934 | 0.192308 |
| detail closed_hat | 0.269188 | 0.313514 |
| detail tom | 0.712435 | 0.713914 |
| individual_toms high_tom | 0.235294 | 0.237037 |
| individual_toms mid_tom | 0.323529 | 0.325926 |
| individual_toms floor_tom | 0.456000 | 0.454910 |

Reference velocity >=32 only; all predictions retained; informational, never gated. PASS/FAIL always uses all reference hits.

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
