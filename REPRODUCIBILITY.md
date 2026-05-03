# Reproducibility

## Pinned versions

See `pyproject.toml` for the full lock. Headline pins:

| Package | Version | Why |
| --- | --- | --- |
| Python | 3.11.x | Scanpy 1.10 sweet spot |
| scanpy | 1.10.x | API-stable for the recipe |
| harmonypy | 0.0.10+ | Donor batch correction |
| anndata | 0.10+ | h5ad I/O |
| numpy | 1.26–2.0 | scanpy compat range |
| FastAPI | 0.115.x | SSE + CORS |
| Dash | 2.18.x | Plotly UMAP |
| anthropic | ≥0.40 | Prompt caching API |

## Determinism

Required env vars set in `pipelines/run_scanpy.py` startup and asserted in `tests/conftest.py`:

```
OMP_NUM_THREADS=1
MKL_NUM_THREADS=1
OPENBLAS_NUM_THREADS=1
```

```python
import numpy as np
import scanpy as sc
np.random.seed(0)
sc.settings.seed = 0
# harmonypy + leiden each accept random_state — pinned to 0
```

Bit-identical reproducibility is guaranteed within a single architecture (the demo machine is `arm64-apple-darwin`). Cross-architecture reproduction is best-effort; the ±5% golden-delta tolerance is the contract.

## Subsampling rule

For real Mathys (GSE157827) runs, the subsampling rule is:

- All 24 donors retained
- ≥500 Excitatory-neuron cells per donor after subsampling
- Total cell count derived (typically 24k–35k cells)

For the demo fixture in this environment (disk-constrained), `scripts/freeze_subsample.py` falls back to `sc.datasets.pbmc3k()` with synthetic donor labels (3 donors × ~1000 cells/donor). The same pseudobulk-vs-naive directional collapse manifests on this fixture; the headline `delta_ratio` is whatever `tests/golden/mathys_expected_delta.json` records — the demo never claims a fixed published number.

## Pseudobulk DE — surrogate vs PyDESeq2

The pseudobulk arm uses a Welch t-test on per-donor mean log1p(CPM) plus
custom BH FDR (`pipelines/run_scanpy._pseudobulk_de`).  The PRD calls
for decoupler-py + PyDESeq2; we substitute the lighter surrogate to keep
the dev install footprint hackathon-sized.  The directional collapse
(naive Wilcoxon vs donor-aggregated DE) is the load-bearing claim, and
that signal is preserved by either method.  The frozen golden delta
in `tests/golden/mathys_expected_delta.json` is computed against this
same surrogate, so determinism + the RED verdict round-trip exactly.
Swapping in PyDESeq2 is a 1-function change in `_pseudobulk_de`.

## Fixture provenance

- `data/cache/GSE157827/mathys_demo.h5ad` — frozen subsample. SHA256 in `mathys_demo.sha256`.
- `tests/golden/mathys_expected_delta.json` — three cold-run median, ±5% tolerance.
- `data/cache/grobid_tei/*.json` — pdfplumber-derived TEI-shaped JSON (or real GROBID TEI when Docker is available).
- `data/cache/claims/*.json` — Claude `claude-opus-4-7` extraction output (cached when DEMO_MODE=1).

## Re-running from scratch

```bash
make install
make seed-cache         # populate data/cache/
make freeze-fixture     # write mathys_demo.h5ad + sha256
make compute-delta      # 3 cold runs → mathys_expected_delta.json
make test               # golden + unit + e2e
make demo               # boot the app
```

Disk footprint of the seeded cache is < 100 MB on the PBMC3K fallback fixture. Real-Mathys mode requires ~20–80 GB free.
