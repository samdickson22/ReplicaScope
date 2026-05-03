# ReplicaScope

> **Drop a biomedical paper, get a verdict on whether it replicates.**
> Open replication infrastructure for single-cell RNA-seq claims, built spec-first with [Kiro](https://kiro.dev).

![demo](replicascope_small.gif)

ReplicaScope ingests a published single-cell paper, extracts its testable claims, refetches the underlying GEO data by accession, reruns the canonical Scanpy + Harmony + pseudobulk-DE recipe, and grades the paper's claims against our rerun — claim by claim — in about 12 seconds.

The headline finding is the **pseudoreplication collapse** first published by Murphy, Fancy & Skene (2023, *eLife*): naive per-cell Wilcoxon vastly inflates the differentially-expressed gene count compared with proper donor-level pseudobulk DESeq2. ReplicaScope reproduces that collapse **live** on a sha256-pinned subsample of Mathys 2019 microglia data, asserting the headline `delta_ratio` against `tests/golden/mathys_expected_delta.json` to within ±5% across three cold runs.

---

## Quickstart for judges (≈3 minutes)

These are the only commands you need.

```bash
# 1. Install uv (Python package manager) — skip if already installed
curl -LsSf https://astral.sh/uv/install.sh | sh
#    Windows PowerShell: irm https://astral.sh/uv/install.ps1 | iex

# 2. Clone and enter
git clone https://github.com/samdickson22/ReplicaScope.git replicascope && cd replicascope

# 3. Configure (cached fixtures are bundled — no API keys required)
cp .env.example .env

# 4. Install dependencies (uv pulls Python 3.11 automatically — ~2 min cold)
make install

# 5. Boot the app
make demo
```

Open <http://localhost:8050> in any modern browser.

To **skip the file picker** for a one-click demo, open this URL instead:

```
http://localhost:8050/?sha=313011904cf2a603b38eb8a89dc4e76da2d01b90f5b833b19789760dd636affc
```

then press **Run replication**. Pipeline streams live; scorecard and UMAP land in ~12 seconds.

> **No API keys are needed for the default demo.** All LLM calls are pre-cached by sha256.
> The `.env.example` template works as-is.

---

## What you'll see

| Tab | Panel | What it shows |
|---|---|---|
| **Run** | 01 Paper | PDF dropzone (or seeded SHA chip when using `?sha=...`) |
| **Run** | 02 Pipeline | Live trace: `ingest → claims.extracted → data.fetch → filter → qc → normalize → log1p → hvg → pca → harmony → neighbors → leiden → umap → de_naive → de_pseudobulk` |
| **Run** | 03 Verdict scorecard | Headline finding callout + per-claim rows (`paper_value` vs `our_value` + verdict pill) |
| **Run** | 04 Embedding | Side-by-side UMAP: paper labels (or donor proxy) vs our Leiden clusters |
| **How this was built** | Spec tree | Live render of `.kiro/specs/`, `.kiro/steering/`, `.kiro/hooks/`, `.kiro/mcp/` from `manifest.json` |

**Headline finding for the demo paper:** the paper claims **1031 DE genes** at FDR<0.05 in excitatory neurons. Our naive per-cell Wilcoxon gets **33** (a 33× directional collapse); donor-level pseudobulk gets **0**. Verdict: **red**. Spread across 3 cold runs: 0.0% (golden tolerance ±5.0%).

---

## Make targets

```
make install         # uv sync --extra dev
make seed-cache      # regenerate the demo PDF + cached fixtures (idempotent)
make demo            # boot FastAPI :8000 + Dash :8050 (DEMO_MODE=1)
make api             # API only
make ui              # UI only
make test            # pytest
make manifest        # regenerate .kiro/manifest.json from on-disk specs/hooks/mcp
```

`make demo` runs both processes in the foreground; `Ctrl-C` stops both. Logs go to stdout.

---

## What's cached vs live

The persistent "Editor's note" banner reads, verbatim:

> Demo mode: GEO data, PDF layout, and Kiro claim extraction are pre-cached; Scanpy + harmonypy + pseudobulk DE pipeline is running live.

| Stage | `DEMO_MODE=1` (default) | `DEMO_MODE=0` |
| --- | --- | --- |
| GEO download (raw counts) | cached `.h5ad`, sha256-pinned | live GEOparse |
| PDF → TEI XML | cached fixture | live GROBID Docker |
| Claim extraction (LLM) | cached JSON | live Anthropic API |
| Scanpy + Harmony pipeline | **live, every run** | **live, every run** |
| Naive vs pseudobulk DE | **live, every run** | **live, every run** |
| Comparator + verdict | **live, every run** | **live, every run** |

The load-bearing computation — the part that actually answers "does this replicate?" — is **never bypassed**. Demo mode only short-circuits I/O the network would otherwise charge us for.

---

## Architecture

Two-process layout:

- **FastAPI orchestrator** on `:8000` — routes: `POST /ingest`, `POST /run`, `GET /runs/{id}/events`, `GET /runs/{id}/processed`, `GET /scorecard`
- **Plotly Dash UI** on `:8050` — calls FastAPI cross-origin via CORS, polls events + scorecard on `dcc.Interval`s

Caches are sha256-keyed under `data/cache/`, so re-running is free. Determinism is unconditional: `OMP_NUM_THREADS=1`, fixed numpy / scanpy seeds, single-threaded BLAS.

Full Mermaid diagram in [`docs/architecture.md`](docs/architecture.md). Pinned versions and provenance in [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md).

---

## Kiro Powers

`.kiro/` is committed at the repo root and is **NOT** in `.gitignore`. The "How this was built" tab in the running app reads it live:

- **6 specs** in `.kiro/specs/` — one per pipeline stage, each with intent, invariants, path of execution, acceptance criteria
- **4 steering docs** in `.kiro/steering/` — coding standards, Scanpy recipe, claim schema, demo-mode policy
- **3 hooks** in `.kiro/hooks/` — automation that runs on spec change, pipeline merge, PDF add
- **2 MCP configs** in `.kiro/mcp/` — GEO accession lookup, Scanpy docs

Full write-up of how Kiro shaped the project (specs, hooks, steering, MCP, vibe coding, what was cheaper or impossible without each) lives in [`docs/kiro.md`](docs/kiro.md).

---

## Tests

```bash
make test
```

Three layers:

| Layer | Path | What it asserts |
|---|---|---|
| Unit | `tests/unit/` | Banner copy invariant, comparator math, scorecard shape, Kiro manifest shape |
| Golden | `tests/golden/` | Frozen scorecard structure for the demo paper survives refactors |
| End-to-end | `tests/e2e/` | Full pipeline run + fault injection (broken h5ad, missing accession, GROBID down) |

Unit tests run in <1 second. The full e2e suite runs the actual Scanpy pipeline on the committed fixture and takes ~30 seconds.

---

## Troubleshooting

**`uv: command not found`** — install with `curl -LsSf https://astral.sh/uv/install.sh | sh`, then reopen your shell or run `source $HOME/.local/bin/env`.

**Python version mismatch** — uv installs the right Python (3.11) automatically on `make install`. If your system Python is pinned, run `uv python install 3.11` once.

**Port 8050 or 8000 already in use** — `lsof -i :8050 -P -n -t | xargs kill` (and same for 8000), or change `API_PORT` / `UI_PORT` in `.env`.

**Browser shows blank page on first load** — try the seeded URL above; it's the simplest path. If you uploaded a PDF instead, watch the `ingest` step in the trace panel. The first run after a clean install can take ~15 seconds because Scanpy lazy-imports `anndata` and `umap-learn` on the first call.

**GROBID errors** — GROBID is optional. Demo mode never calls it; pdfplumber fallback handles `DEMO_MODE=0` if Docker isn't running. To run GROBID anyway: `docker compose up -d grobid`.

**Want to run with a real LLM?** — set `ANTHROPIC_API_KEY` in `.env` and `DEMO_MODE=0`. Demo mode does **not** require an API key; the cached `data/cache/claims/<sha>.json` is read directly.

---

## License

MIT. See [`LICENSE`](LICENSE).
