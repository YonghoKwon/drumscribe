# band_mix — raw onset evaluation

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

All counts and per-track scores: corresponding JSON. Matching: same class, 1:1, ±50ms, before quantization.
