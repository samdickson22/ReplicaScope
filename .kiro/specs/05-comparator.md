# Spec 05 — Comparator (claims × rerun → scorecard)

## Intent
For each typed claim, compute the rerun's analogous quantity, get a
bootstrap noise floor, and assign a verdict (RED / YELLOW / GREEN).
Produce a scorecard JSON the UI can render with zero further logic.

## Invariants
- Per-scope dispatch: `DE | cluster_count | marker | effect_size`.
- Verdict thresholds:
  - RED   if observed > 5 × noise_p95
  - YELLOW if observed > 2 × noise_p95
  - GREEN otherwise
- Unknown scope → YELLOW (never GREEN — silent pass would erode trust).
- Bootstrap: 1000 resamples, statistic in `{std, mean}`, seed=0.
- Marker overlap: case-insensitive Jaccard.
- DEG-count delta: `delta_ratio = naive / max(pb, 1)` — denominator clamp avoids div-zero.

## Acceptance
- Reading `tests/golden/mathys_scorecard.json` round-trips through `build_scorecard`.
- First DE-scope RED row's `claim_id` appears in `scorecard.headline_red_row_id`.
- Verdict is byte-deterministic for the same `(claim, rerun, noise)` triple.
