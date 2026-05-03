# Steering — Claim record schema

A claim is a single testable assertion the paper makes.  It must be
structured enough that the comparator can score it mechanically.

```json
{
  "claim_id":         "C-001",
  "claim_text":       "Disease cells show 549 DEGs vs control in microglia",
  "scope":            "DE | cluster_count | marker | effect_size",
  "paper_value":      549,
  "expected_direction": "up | down | null",
  "where_in_paper":   "Methods §2.3, Fig 2C"
}
```

Rules:
- `claim_id` is stable across re-extractions of the same text (sha256 of `claim_text`).
- `scope` controls dispatch in the comparator — adding a new scope means adding a comparator branch.
- Unknown / fuzzy claims → `scope: unknown`, comparator returns YELLOW.
- `paper_value` is whatever the paper reports — a number, a list of marker genes, an effect size.  The comparator decides how to compare based on `scope`.
