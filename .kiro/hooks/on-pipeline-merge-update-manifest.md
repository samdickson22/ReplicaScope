# Hook — on pipeline merge, refresh Kiro manifest

**Trigger**: post-merge into main where any of these changed:
`pipelines/**`, `comparator/**`, `.kiro/**`.

**Action**:
1. Run `python scripts/build_kiro_manifest.py`.
2. Commit the regenerated `.kiro/manifest.json` (counts + per-file titles).
3. The "How this was built" tab will then show the new counts header
   on next page load — no UI redeploy needed.
