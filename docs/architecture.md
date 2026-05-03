# ReplicaScope — architecture

```mermaid
flowchart LR
  user[User: judge / researcher] -->|upload PDF| Dash[Dash 8050]
  Dash -->|POST /ingest| API[FastAPI 8000]
  Dash -->|POST /run| API
  Dash -.->|poll /runs/.../events| API
  Dash -.->|poll /scorecard| API
  API -->|sha256 → TEI| TeiCache[(data/cache/grobid_tei)]
  API -->|sha256 → claims| ClaimCache[(data/cache/claims)]
  API -->|claim extract| Claude[Anthropic API<br/>claude-opus-4-7]
  API -->|accession| GeoCache[(data/cache/GSE…)]
  API -->|run_recipe| Pipeline[Scanpy 1.10 +<br/>harmonypy +<br/>pseudobulk DE]
  Pipeline -->|processed.h5ad| Runs[(data/runs/<br/>run_id)]
  API -->|build_scorecard| Comparator[comparator/<br/>verdict.py]
  Comparator -->|JSON| API
  API -->|persist| LastGood[(data/runs/last_good)]
  Dash -->|.kiro/manifest| KiroTab[Kiro tab]
```

## Two processes, no proxy
- **FastAPI** owns ingest + claims + pipeline + comparator + Kiro manifest.
- **Dash** owns the UI, polls `/runs/{id}/events` and `/scorecard`, and reads `processed.h5ad` directly off disk for UMAP rendering.
- CORS allow-list scopes browser → API to `localhost:8050` only.

## Determinism
Threads pinned to 1 (`OMP/MKL/OPENBLAS/VECLIB/NUMEXPR_NUM_THREADS=1`)
**before** numpy import via `pipelines/_determinism.py`.  Seeds = 0
everywhere.  Three cold runs agree on `delta_ratio` within ±5% — see
`tests/golden/mathys_expected_delta.json`.

## Failure modes
- Live Claude down → cached claims path + banner amendment ("Live extraction unavailable").
- Pipeline exception → `pipeline.degraded` event + last-good scorecard replay.
- Unknown sha256 on `/run` → 404 (not 500); user re-ingests.
