# Spec 06 — Scorecard UI (Dash, two-tab layout)

## Intent
Render the verdict scorecard with the **RED-row pulse** as the
designed-moment, plus the side-by-side UMAP panel (paper-labeled vs
our-pipeline) and the streaming trace.  Second tab (`How this was
built`) reads `.kiro/manifest.json` and shows the Kiro Powers artifact.

## Invariants
- Demo banner copy (US-08) is **byte-exact** — guarded by `tests/unit/test_banner.py`.
- Headline RED row carries `class="rs-pulse-red"` so the CSS
  `@keyframes rs-pulse-red` animation lights it up.
- Kiro tab counts header is rendered from `manifest.counts`,
  not hard-coded — change a spec, regen, the header updates.
- SSE stream consumed via plain `EventSource` — no socket library.

## Acceptance
- Banner rendered on every page; verbatim string matches BANNER_COPY.
- First RED row visibly pulses at 1 Hz (CSS animation).
- Clicking a Kiro node loads its raw markdown into the side panel.
- UMAP panel falls back to donor-coloring if `paper_labels.csv` missing.
