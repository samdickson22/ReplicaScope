# Spec 04 — Scanpy Pipeline (h5ad → processed.h5ad)

## Intent
The **load-bearing** stage: run the canonical Scanpy recipe and produce
both the naive per-cell DEG list AND the donor-level pseudobulk DEG
list, so the comparator can compute the pseudoreplication-collapse
ratio.

## Invariants
- Determinism env (`OMP/MKL/OPENBLAS/VECLIB/NUMEXPR_NUM_THREADS=1`) applied
  **before** numpy import — see `pipelines/_determinism.py`.
- Seeds: numpy=0, scanpy=0 — set at the top of every entry point.
- Naive DE: per-cell Wilcoxon on log1p(CPM).
- Pseudobulk DE: per-donor mean → Welch t-test → BH FDR (custom; no statsmodels dep).
- Bit-deterministic across three cold runs on the same machine within ±5%.

## Path of execution
filter_cells → calculate_qc_metrics → normalize_total →
log1p → highly_variable_genes → scale → pca → harmony →
neighbors → leiden → rank_genes_groups (naive) → pseudobulk_de (truth)

Each transition emits an SSE `stage` event with `{started|ok|failed}`.

## Acceptance
- 3 cold runs produce identical DEG counts (`spread_fraction == 0`).
- `delta_ratio = naive / max(pb, 1) > 5` on the demo fixture
  (RED-row threshold per US-04).
- `processed.h5ad` carries `obsm["X_umap"]`, `obs["leiden"]`,
  `uns["rank_genes_groups"]`, `uns["pseudobulk_de"]`.
