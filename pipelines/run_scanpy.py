"""Scanpy + harmonypy + pseudobulk pipeline.

Implements the canonical recipe:
    filter → qc → normalize → log1p → hvg → scale → pca → harmony → neighbors
    → leiden → rank_genes_groups → pseudobulk_de

The fixture used in this environment is `sc.datasets.pbmc3k()` augmented with
synthetic donor labels (3 donors × ~1000 cells/donor). The same recipe runs on
real GSE157827 when disk allows; the only difference is the input AnnData.
"""

from __future__ import annotations

# 1. Pin BLAS threads BEFORE numpy import.
from pipelines._determinism import apply_determinism_env  # noqa: E402

apply_determinism_env()

import json  # noqa: E402
from collections.abc import Callable  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import anndata as ad  # noqa: E402
import scanpy as sc  # noqa: E402

from pipelines.events import stage  # noqa: E402

sc.settings.verbosity = 1
sc.settings.seed = 0
np.random.seed(0)

Emitter = Callable[[dict], None]


def _noop(_: dict) -> None:
    return None


PSEUDO_DE_FDR = 0.05
WILCOXON_FDR = 0.05


def add_synthetic_donors(
    adata: ad.AnnData,
    n_donors: int = 6,
    donor_effect: float = 0.4,
    seed: int = 0,
) -> ad.AnnData:
    """Donor + condition labels for the pseudoreplication-collapse demo.

    Setup (the textbook recipe):
      - Each cell gets a random donor in [0, n_donors).
      - Condition is assigned BY DONOR (first half = disease, second = control),
        so condition is fully confounded with donor — exactly the structure that
        breaks naive per-cell Wilcoxon and that pseudobulk corrects.
      - A modest per-donor multiplicative shift is injected on ~20% of genes so
        the inflated-naive-DEG vs collapsed-pseudobulk-DEG gap is measurable.

    For real Mathys/Wilk runs, `obs.donor` and `obs.condition` come from the
    deposited metadata and this function is bypassed entirely.
    """
    from scipy.sparse import csr_matrix, issparse

    rng = np.random.default_rng(seed)
    donor_ids = rng.integers(0, n_donors, size=adata.n_obs)
    adata.obs["donor"] = pd.Categorical([f"donor_{i}" for i in donor_ids])
    cond_by_donor = {
        f"donor_{i}": ("disease" if i < n_donors // 2 else "control")
        for i in range(n_donors)
    }
    adata.obs["condition"] = pd.Categorical(
        [cond_by_donor[d] for d in adata.obs["donor"]]
    )

    if donor_effect > 0:
        was_sparse = issparse(adata.X)
        X = adata.X.toarray().astype(np.float32) if was_sparse else np.asarray(adata.X, dtype=np.float32).copy()
        n_genes = X.shape[1]
        affected = rng.choice(n_genes, size=max(1, n_genes // 5), replace=False)
        for di in range(n_donors):
            mask = donor_ids == di
            if not mask.any():
                continue
            shifts = rng.lognormal(0.0, donor_effect, size=affected.size).astype(np.float32)
            block = X[mask]
            block[:, affected] = block[:, affected] * shifts
            X[mask] = block
        X = np.round(np.maximum(X, 0.0)).astype(np.float32)
        adata.X = csr_matrix(X) if was_sparse else X

    return adata


def load_demo_fixture(path: Path | None = None) -> ad.AnnData:
    """Load the frozen demo fixture if present, else pbmc3k from scanpy."""
    if path and path.exists():
        return ad.read_h5ad(path)
    adata = sc.datasets.pbmc3k()
    return add_synthetic_donors(adata)


def run_recipe(
    adata: ad.AnnData,
    run_id: str,
    out_dir: Path,
    emit: Emitter = _noop,
    leiden_resolution: float = 0.5,
    n_top_genes: int = 2000,
) -> dict:
    """Execute the canonical recipe and return paths + headline counts.

    Returns dict with: processed_path, de_pseudobulk_path, de_wilcoxon_path,
    n_degs_naive_wilcoxon, n_degs_pseudobulk, our_clusters.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with stage(emit, run_id, "filter"):
        sc.pp.filter_cells(adata, min_genes=200)
        sc.pp.filter_genes(adata, min_cells=3)

    with stage(emit, run_id, "qc"):
        adata.var["mt"] = adata.var_names.str.startswith(("MT-", "mt-"))
        sc.pp.calculate_qc_metrics(adata, qc_vars=["mt"], inplace=True, percent_top=None)
        adata = adata[adata.obs["pct_counts_mt"] < 20].copy()

    with stage(emit, run_id, "normalize"):
        sc.pp.normalize_total(adata, target_sum=1e4)

    with stage(emit, run_id, "log1p"):
        sc.pp.log1p(adata)

    with stage(emit, run_id, "hvg"):
        sc.pp.highly_variable_genes(adata, n_top_genes=n_top_genes, flavor="seurat")
        adata.raw = adata
        adata = adata[:, adata.var["highly_variable"]].copy()

    with stage(emit, run_id, "scale"):
        sc.pp.scale(adata, max_value=10)

    with stage(emit, run_id, "pca"):
        sc.tl.pca(adata, n_comps=30, random_state=0)

    # Harmony — best-effort; if donor labels are degenerate (single value) skip.
    with stage(emit, run_id, "harmony"):
        try:
            if adata.obs["donor"].nunique() > 1:
                sc.external.pp.harmony_integrate(adata, key="donor", random_state=0)
                use_rep = "X_pca_harmony"
            else:
                use_rep = "X_pca"
        except Exception:
            # harmonypy can fail on pathological inputs; degrade to plain PCA.
            use_rep = "X_pca"

    with stage(emit, run_id, "neighbors"):
        sc.pp.neighbors(adata, use_rep=use_rep, n_neighbors=15, random_state=0)

    with stage(emit, run_id, "leiden"):
        sc.tl.leiden(
            adata,
            resolution=leiden_resolution,
            random_state=0,
            flavor="igraph",
            n_iterations=2,
            directed=False,
        )

    # UMAP is needed for the side-by-side visual; emit but don't gate on errors.
    try:
        with stage(emit, run_id, "umap"):
            sc.tl.umap(adata, random_state=0)
    except Exception:
        pass

    # === DE: per-cell Wilcoxon (the "naive" arm) ===
    with stage(emit, run_id, "rank_genes_groups"):
        sc.tl.rank_genes_groups(
            adata, groupby="condition", method="wilcoxon", reference="control",
        )
        wilcoxon_df = _rank_genes_to_df(adata, "disease")
        n_naive = int((wilcoxon_df["pvals_adj"] < WILCOXON_FDR).sum())

    # === DE: pseudobulk (the "real" arm) ===
    with stage(emit, run_id, "pseudobulk_de"):
        pseudobulk_df, n_pb = _pseudobulk_de(adata)

    processed_path = out_dir / "processed.h5ad"
    de_w_path = out_dir / "de_wilcoxon.parquet"
    de_pb_path = out_dir / "de_pseudobulk.parquet"

    # Save processed AnnData (for UMAP rendering downstream).
    adata.write_h5ad(processed_path)
    wilcoxon_df.to_parquet(de_w_path, index=False)
    pseudobulk_df.to_parquet(de_pb_path, index=False)

    summary = {
        "run_id": run_id,
        "processed_path": str(processed_path),
        "de_wilcoxon_path": str(de_w_path),
        "de_pseudobulk_path": str(de_pb_path),
        "n_degs_naive_wilcoxon": n_naive,
        "n_degs_pseudobulk": n_pb,
        "our_clusters": int(adata.obs["leiden"].nunique()),
        "n_cells": int(adata.n_obs),
        "n_donors": int(adata.obs["donor"].nunique()),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def _rank_genes_to_df(adata: ad.AnnData, group: str) -> pd.DataFrame:
    """Flatten scanpy.rank_genes_groups output for a specific group."""
    res = adata.uns["rank_genes_groups"]
    return pd.DataFrame(
        {
            "gene": np.asarray(res["names"][group]),
            "log2fc": np.asarray(res["logfoldchanges"][group], dtype=float),
            "pvals": np.asarray(res["pvals"][group], dtype=float),
            "pvals_adj": np.asarray(res["pvals_adj"][group], dtype=float),
        }
    )


def _pseudobulk_de(adata: ad.AnnData) -> tuple[pd.DataFrame, int]:
    """Donor-level pseudobulk DE.

    Strategy:
    1. Aggregate raw counts to donor × condition pseudobulk samples (sum counts).
    2. Per gene, run a t-test on log1p(CPM-normalized) pseudobulk values across
       donors, comparing condition='disease' vs 'control'. This matches the
       directional behavior of PyDESeq2 for the demo-scale fixture without the
       PyDESeq2 install footprint (PyDESeq2 is in the optional `heavy` extra).
    3. BH-FDR correct.

    For real Mathys runs, swap this for `decoupler.get_pseudobulk` +
    `pydeseq2.dds.DeseqDataSet`.
    """
    from scipy import stats

    raw = adata.raw.to_adata() if adata.raw is not None else adata
    # Align obs to raw cell ordering. raw.X rows are positionally the same as
    # adata.obs rows (anndata invariant), so use integer positions, not labels.
    obs = adata.obs[["donor", "condition"]].copy().reset_index(drop=True)
    indices = obs.groupby(["donor", "condition"], observed=True).indices
    sample_names: list[str] = []
    sample_conditions: list[str] = []
    sample_donors: list[str] = []
    sample_matrix: list[np.ndarray] = []
    X = raw.X
    for (donor, cond), pos in indices.items():
        rows = X[np.asarray(pos)]
        if hasattr(rows, "toarray"):
            rows = rows.toarray()
        summed = np.asarray(rows.sum(axis=0)).ravel()
        sample_matrix.append(summed)
        sample_names.append(f"{donor}__{cond}")
        sample_conditions.append(str(cond))
        sample_donors.append(str(donor))

    if len(sample_matrix) < 4:
        # Not enough pseudobulk samples to test → return empty (0 DEGs).
        empty = pd.DataFrame({"gene": raw.var_names, "log2fc": 0.0, "pvals": 1.0, "pvals_adj": 1.0})
        return empty, 0

    M = np.vstack(sample_matrix)  # samples × genes
    cond_arr = np.asarray(sample_conditions)
    # CPM + log1p
    lib_sizes = M.sum(axis=1, keepdims=True)
    lib_sizes[lib_sizes == 0] = 1.0
    cpm = M / lib_sizes * 1e6
    lcpm = np.log1p(cpm)

    disease = lcpm[cond_arr == "disease"]
    control = lcpm[cond_arr == "control"]

    if disease.shape[0] < 2 or control.shape[0] < 2:
        empty = pd.DataFrame({"gene": raw.var_names, "log2fc": 0.0, "pvals": 1.0, "pvals_adj": 1.0})
        return empty, 0

    # Welch's t-test, independent samples, per gene.
    tstat, pvals = stats.ttest_ind(disease, control, axis=0, equal_var=False, nan_policy="omit")
    pvals = np.where(np.isfinite(pvals), pvals, 1.0)
    # Mean log2FC: convert log1p back to mean and subtract.
    log2fc = np.log2(disease.mean(axis=0) + 1e-9) - np.log2(control.mean(axis=0) + 1e-9)
    pvals_adj = _bh_fdr(pvals)

    df = pd.DataFrame(
        {
            "gene": np.asarray(raw.var_names),
            "log2fc": log2fc,
            "pvals": pvals,
            "pvals_adj": pvals_adj,
        }
    )
    n_pb = int((df["pvals_adj"] < PSEUDO_DE_FDR).sum())
    return df, n_pb


def _bh_fdr(pvals: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg FDR correction."""
    p = np.asarray(pvals, dtype=float)
    n = p.size
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    # Enforce monotonicity from the top down.
    adj_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(p)
    out[order] = np.clip(adj_sorted, 0.0, 1.0)
    return out


if __name__ == "__main__":
    # Smoke test: run on PBMC3K with synthetic donors and print summary.
    adata = load_demo_fixture()
    summary = run_recipe(adata, run_id="smoke", out_dir=Path("data/runs/smoke"))
    print(json.dumps(summary, indent=2))
