# Spec 02 — Claim Extraction (Kiro → typed claim graph)

## Intent
Convert a paper's text into a small list of **testable claims** with
structured scope (DE / cluster_count / marker / effect_size) so the
comparator can score them mechanically.

## Invariants
- Single ephemeral cache breakpoint on the system prompt
  (schema + 3 few-shot examples).  Drift the system prompt → kill the cache hit.
- Two-pass: cheap regex pass extracts accessions; expensive Kiro pass
  extracts claim records.
- Backing model: `claude-opus-4-7` primary, `claude-haiku-4-5` for the cheap pass.
- Output cached by sha256 of input text → `data/cache/claims/{sha256}.json`.

## Claim record shape
```json
{
  "claim_id": "C-001",
  "claim_text": "...",
  "scope": "DE | cluster_count | marker | effect_size",
  "paper_value": <number | string | list>,
  "expected_direction": "up | down | null",
  "where_in_paper": "Methods §..., Fig 2"
}
```

## Acceptance
- Same input text → byte-identical JSON output (cache hit).
- A representative Mathys excerpt yields ≥1 DE claim with `expected_direction`.
- Claim JSON is loadable by the comparator without translation.
