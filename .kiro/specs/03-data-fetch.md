# Spec 03 — Data Fetch (GEO accession → h5ad)

## Intent
Resolve a GEO accession to a local AnnData file.  In demo mode we serve
pre-frozen sha256-pinned subsamples; in real mode we'd hit GEOparse +
sra-toolkit + a Cell Ranger pass.

## Invariants
- Returned record always carries `{accession, h5ad_path, sha256, sha256_match, expected_sha256}`.
- Demo mode never hits the network — the on-disk fixture **is** the contract.
- Frozen subsamples live under `data/cache/{ACCESSION}/` and are git-LFS-eligible.

## Path of execution
1. Lookup accession in static map (GSE157827 → mathys_demo.h5ad,
   GSE150728 → wilk_demo.h5ad).
2. Compute sha256 of the resolved file.
3. Compare with `expected_sha256` recorded at freeze time
   (`data/cache/{ACC}/manifest.json`).

## Acceptance
- `sha256_match=true` for any unmodified demo fixture.
- Missing accession returns a structured error, never a 500.
- A user can `freeze_subsample.py` + commit a new fixture without code changes.
