"""Run the pipeline N times cold and write tests/golden/mathys_expected_delta.json.

The 3-cold-run gate is the determinism check: all three runs must agree to
within ±5% on `delta_ratio`. The median is the load-bearing demo claim.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import statistics
import sys
import time
from pathlib import Path

# Project root on sys.path.
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from pipelines._determinism import apply_determinism_env  # noqa: E402

apply_determinism_env()

import anndata as ad  # noqa: E402

from pipelines.run_scanpy import run_recipe  # noqa: E402


GOLDEN_PATH = Path("tests/golden/mathys_expected_delta.json")
FIXTURE_PATH = Path("data/cache/GSE157827/mathys_demo.h5ad")
SHA_PATH = Path("data/cache/GSE157827/mathys_demo.sha256")


def fixture_sha256() -> str:
    if not SHA_PATH.exists():
        return ""
    return SHA_PATH.read_text().split()[0].strip()


def one_run(run_id: str) -> dict:
    adata = ad.read_h5ad(FIXTURE_PATH)
    out_dir = Path(f"data/runs/{run_id}")
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = run_recipe(adata, run_id=run_id, out_dir=out_dir)
    n_naive = summary["n_degs_naive_wilcoxon"]
    n_pb = summary["n_degs_pseudobulk"]
    delta_ratio = float(n_naive) / float(max(n_pb, 1))
    return {
        "run_id": run_id,
        "n_degs_naive_wilcoxon": n_naive,
        "n_degs_pseudobulk": n_pb,
        "delta_ratio": delta_ratio,
        "our_clusters": summary["our_clusters"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3, help="cold runs (default 3)")
    args = parser.parse_args()

    if not FIXTURE_PATH.exists():
        print(f"[delta] fixture missing: {FIXTURE_PATH}; run `make freeze-fixture` first.", file=sys.stderr)
        return 2

    results = []
    started = time.time()
    for i in range(args.runs):
        r = one_run(run_id=f"cold_{i}")
        print(f"[delta] cold run {i}: naive={r['n_degs_naive_wilcoxon']} pb={r['n_degs_pseudobulk']} ratio={r['delta_ratio']:.2f}x clusters={r['our_clusters']}")
        results.append(r)
    elapsed = time.time() - started

    ratios = [r["delta_ratio"] for r in results]
    median_ratio = statistics.median(ratios)
    if args.runs >= 2:
        spread = (max(ratios) - min(ratios)) / max(median_ratio, 1e-9)
        within_tol = spread <= 0.05
    else:
        spread = 0.0
        within_tol = True

    naives = [r["n_degs_naive_wilcoxon"] for r in results]
    pbs = [r["n_degs_pseudobulk"] for r in results]

    payload = {
        "subsample_sha256": fixture_sha256(),
        "n_degs_naive_wilcoxon": int(statistics.median(naives)),
        "n_degs_pseudobulk": int(statistics.median(pbs)),
        "delta_ratio": float(median_ratio),
        "tolerance_pct": 5.0,
        "all_runs": results,
        "spread_fraction": float(spread),
        "within_tolerance": bool(within_tol),
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "machine_arch": f"{platform.machine()}-{platform.system().lower()}",
        "elapsed_seconds": float(elapsed),
        "fixture": str(FIXTURE_PATH),
        "note": (
            "Demo fixture is PBMC3K + 3 synthetic donors (PBMC3K fallback). "
            "Real Mathys runs replace the fixture without touching this script."
        ),
    }
    GOLDEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    GOLDEN_PATH.write_text(json.dumps(payload, indent=2))
    print(f"[delta] median delta_ratio = {median_ratio:.2f}x  (spread={spread*100:.1f}%, within ±5%: {within_tol})")
    print(f"[delta] wrote {GOLDEN_PATH}")
    return 0 if within_tol else 1


if __name__ == "__main__":
    sys.exit(main())
