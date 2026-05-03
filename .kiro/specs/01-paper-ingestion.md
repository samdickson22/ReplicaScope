# Spec 01 — Paper Ingestion (PDF → TEI-shaped JSON)

## Intent
Accept a research PDF (≤50 MB) and produce a structured JSON document
(title / abstract / methods / body sections) that downstream stages
can read without re-parsing the PDF.

## Invariants
- 50 MB hard cap on PDF size — reject larger files at the API edge.
- Sha256 of the raw PDF bytes is the cache key.
- Output JSON shape is **TEI-shaped** so a real GROBID upgrade is a swap, not a rewrite.

## Path of execution
1. `app/api/main.py:POST /ingest` accepts multipart PDF.
2. `pipelines/ingest_pdf.ingest_pdf(bytes, prefer_grobid=True)`:
   - try GROBID at `http://localhost:8070` (Docker compose service)
   - on connection refused / non-200 → pdfplumber fallback
3. Cache by sha256 → `data/cache/grobid_tei/{sha256}.json`.

## Acceptance
- Same PDF posted twice returns identical sha256 and `cache_hit=true` on call 2.
- pdfplumber fallback is byte-deterministic for our two demo PDFs.
- Sections list is non-empty for any normal article.
