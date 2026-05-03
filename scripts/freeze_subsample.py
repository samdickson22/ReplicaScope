"""Freeze the demo fixture h5ad and write its sha256.

For Mathys-scale runs this would download GSE157827 from GEO, subsample by the
24-donor / ≥500-Excitatory-cells-per-donor rule, and write
data/cache/GSE157827/mathys_demo.h5ad.

For the disk-constrained dev environment, this falls back to PBMC3K plus
synthetic donor labels and writes the SAME path so downstream code is unchanged.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

# Make the project root importable when this script is invoked directly.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

# Determinism env BEFORE numpy.
from pipelines._determinism import apply_determinism_env  # noqa: E402

apply_determinism_env()

import numpy as np  # noqa: E402
import scanpy as sc  # noqa: E402

from pipelines.run_scanpy import add_synthetic_donors  # noqa: E402


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    np.random.seed(0)
    out_dir = Path("data/cache/GSE157827")
    out_dir.mkdir(parents=True, exist_ok=True)
    fixture_path = out_dir / "mathys_demo.h5ad"
    sha_path = out_dir / "mathys_demo.sha256"
    manifest_path = out_dir / "manifest.json"

    print("[freeze] downloading PBMC3K fallback fixture (Mathys real-data path requires ~80GB disk)…")
    adata = sc.datasets.pbmc3k()
    adata = add_synthetic_donors(adata, n_donors=6, donor_effect=0.4, seed=0)

    # Tiny-but-real subsample structure: keep the natural 2700 cells.
    print(f"[freeze] cells={adata.n_obs} genes={adata.n_vars} donors={adata.obs['donor'].nunique()}")
    adata.write_h5ad(fixture_path)

    digest = sha256_of(fixture_path)
    sha_path.write_text(f"{digest}  mathys_demo.h5ad\n")
    manifest_path.write_text(
        json.dumps(
            {
                "fixture": str(fixture_path.name),
                "sha256": digest,
                "n_cells": int(adata.n_obs),
                "n_genes": int(adata.n_vars),
                "n_donors": int(adata.obs["donor"].nunique()),
                "source": "scanpy.datasets.pbmc3k() + synthetic donors (PBMC3K fallback)",
                "note": (
                    "Real GSE157827 fixture-freeze requires ~80GB disk and lives "
                    "in scripts/freeze_mathys_real.py (not run in this env)."
                ),
            },
            indent=2,
        )
    )
    print(f"[freeze] wrote {fixture_path}")
    print(f"[freeze] sha256: {digest}")
    print(f"[freeze] manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
