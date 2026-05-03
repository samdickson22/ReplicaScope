# Hook — on new PDF added, seed claim cache

**Trigger**: a new PDF lands under `data/papers/` (uncommitted area).

**Action**:
1. Hash the PDF (sha256).
2. If `data/cache/claims/{sha256}.json` is missing, run
   `python -m pipelines.extract_claims --pdf <path>` to populate it.
3. This makes the demo path cache-warm before any judge hits "Run".
