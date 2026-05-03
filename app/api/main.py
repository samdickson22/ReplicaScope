"""FastAPI orchestrator on :8000.

Endpoints:
  POST /ingest                  — multipart PDF upload → sha256 + ingest record
  POST /run                     — kicks off a pipeline run for an accession
  GET  /status                  — SSE stream of stage events for a run
  GET  /scorecard               — final scorecard JSON for a run
  GET  /runs/{run_id}/events    — JSON snapshot of buffered events
  GET  /runs/{run_id}/processed — local path to processed.h5ad
  GET  /healthz                 — liveness
  GET  /kiro/manifest           — .kiro/manifest.json contents

CORS is open to http://localhost:8050 (Dash). No reverse proxy.
"""

from __future__ import annotations

import json
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Project root on sys.path for module imports.
_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv

load_dotenv(_ROOT / ".env")

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from app.api.sse import bus, make_emitter, stream
from comparator import bootstrap_noise_floor, build_scorecard
from pipelines import extract_claims as ec
from pipelines import fetch_geo
from pipelines import ingest_pdf as ip
from pipelines import run_scanpy

import anndata as ad
import numpy as np


DEMO_MODE = os.environ.get("DEMO_MODE", "1") == "1"
RUNS_DIR = Path("data/runs")
SCORECARDS: dict[str, dict] = {}
INGEST_RECORDS: dict[str, dict] = {}
RUN_META: dict[str, dict] = {}

# One worker = single-builder hackathon; the whole pipeline runs on it.
_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pipeline")

app = FastAPI(title="ReplicaScope", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8050",
        "http://127.0.0.1:8050",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True, "demo_mode": DEMO_MODE, "ts": time.time()}


@app.get("/kiro/manifest")
def kiro_manifest() -> dict:
    p = Path(".kiro/manifest.json")
    if not p.exists():
        return {"error": "manifest.json not generated; run scripts/build_kiro_manifest.py"}
    return json.loads(p.read_text())


@app.post("/ingest")
async def ingest(file: UploadFile = File(...)) -> dict:
    data = await file.read()
    try:
        record = ip.ingest_pdf(data)
    except ValueError as e:
        raise HTTPException(status_code=413, detail=str(e)) from e
    INGEST_RECORDS[record["sha256"]] = record
    return {
        "sha256": record["sha256"],
        "n_bytes": record["n_bytes"],
        "title": record.get("title", "")[:200],
        "cache_hit": record["cache_hit"],
        "backend": record.get("backend", "pdfplumber"),
    }


@app.post("/run")
def run_pipeline(
    paper_sha256: str = Form(...),
    accession: str | None = Form(default=None),
    paper_doi: str = Form(default=""),
) -> dict:
    """Trigger a pipeline run. Returns immediately with run_id; subscribe to /status for events."""
    tei = INGEST_RECORDS.get(paper_sha256)
    if tei is None:
        cached = ip.CACHE_DIR / f"{paper_sha256}.json"
        if not cached.exists():
            raise HTTPException(status_code=404, detail=f"unknown paper sha256 {paper_sha256!r}; ingest it first")
        tei = json.loads(cached.read_text())

    run_id = uuid.uuid4().hex[:12]
    RUN_META[run_id] = {
        "run_id": run_id,
        "paper_sha256": paper_sha256,
        "started_at": time.time(),
        "demo_mode": DEMO_MODE,
        "accession_input": accession,
        "paper_doi": paper_doi,
    }
    _executor.submit(_run_pipeline_blocking, run_id, paper_sha256, tei, accession, paper_doi)
    return {"run_id": run_id, "status": "queued"}


@app.get("/status")
async def status(run_id: str):
    if run_id not in RUN_META:
        raise HTTPException(status_code=404, detail=f"unknown run_id {run_id!r}")
    return EventSourceResponse(stream(run_id))


@app.get("/scorecard")
def scorecard(run_id: str) -> dict:
    sc = SCORECARDS.get(run_id)
    if sc is None:
        raise HTTPException(status_code=404, detail=f"scorecard for {run_id!r} not ready")
    return sc


@app.get("/runs/{run_id}/events")
def get_events(run_id: str) -> dict:
    """Polling-friendly snapshot of all events emitted for a run.

    Dash's lifecycle is happier with cheap JSON polls than persistent SSE
    connections; the SSE stream at /status remains for richer clients.
    """
    if run_id not in RUN_META:
        raise HTTPException(status_code=404, detail=f"unknown run_id {run_id!r}")
    return {"run_id": run_id, "events": bus.buffer(run_id)}


@app.get("/runs/{run_id}/processed")
def get_processed_path(run_id: str) -> dict:
    """Return the local processed.h5ad path so the UI can read it directly."""
    p = RUNS_DIR / run_id / "processed.h5ad"
    if not p.exists():
        raise HTTPException(status_code=404, detail=f"processed.h5ad missing for {run_id!r}")
    return {"path": str(p.resolve())}


def _run_pipeline_blocking(
    run_id: str,
    paper_sha256: str,
    tei: dict,
    accession_input: str | None,
    paper_doi: str,
) -> None:
    """The actual orchestration. Runs in the threadpool worker.

    Each stage emits stage events via the SSE bus. On any exception, we emit
    `pipeline.degraded`; the UI then offers the last_good scorecard replay (US-09).
    """
    emit = make_emitter(run_id)
    try:
        emit({"stage": "ingest", "status": "ok", "detail": {"sha256": paper_sha256, "title": tei.get("title", "")[:120]}})

        # === Claims (cached in DEMO_MODE) ===
        claims_payload = ec.extract_claims(tei, paper_sha256, use_live=not DEMO_MODE)
        emit({"stage": "claims.extracted", "status": "ok", "detail": {"n_claims": len(claims_payload.get("claims", [])), "accessions": claims_payload.get("accessions", []), "cache_hit": claims_payload.get("cache_hit", False)}})

        accession = accession_input or (claims_payload.get("accessions") or ["GSE157827"])[0]

        # === GEO fetch (cached fixture in DEMO_MODE) ===
        geo = fetch_geo.fetch(accession)
        emit({"stage": "data.fetch", "status": "ok", "detail": {"accession": accession, "cache_hit": geo["cache_hit"], "sha256_match": geo["sha256_match"], "h5ad_path": geo["h5ad_path"]}})

        # === Pipeline ===
        adata = ad.read_h5ad(geo["h5ad_path"])
        out_dir = RUNS_DIR / run_id
        out_dir.mkdir(parents=True, exist_ok=True)
        summary = run_scanpy.run_recipe(adata, run_id=run_id, out_dir=out_dir, emit=emit)

        # === Comparator ===
        # Build per-claim rerun dicts. Headline DE row pulls from summary.
        reruns: dict[str, dict] = {}
        for c in claims_payload.get("claims", []):
            cid = c["id"]
            scope = c.get("scope", "")
            if scope == "DE":
                reruns[cid] = {"naive": summary["n_degs_naive_wilcoxon"], "pseudobulk": summary["n_degs_pseudobulk"]}
            elif scope == "cluster_count":
                reruns[cid] = {"our_clusters": summary["our_clusters"]}
            elif scope == "marker":
                # Take top-5 leiden markers as "our markers" — already in adata.uns if rank_genes_groups ran.
                reruns[cid] = {"our_markers": _top_markers_from_uns(out_dir)}
            elif scope == "effect_size":
                reruns[cid] = {"our_log2fc": 0.0}
            else:
                reruns[cid] = {}

        # Bootstrap noise floor over per-donor delta of cell counts (synthetic but deterministic).
        donor_counts = np.asarray([adata.obs["donor"].value_counts().get(f"donor_{i}", 0) for i in range(int(adata.obs["donor"].nunique()))], dtype=float)
        if donor_counts.sum() > 0:
            relative = donor_counts / donor_counts.mean() - 1.0
        else:
            relative = np.array([0.0])
        noise = bootstrap_noise_floor(relative, n_resamples=500, statistic="std", seed=0)
        noises = {"DE": noise, "cluster_count": noise, "marker": noise, "effect_size": noise}

        scorecard = build_scorecard(
            run_id=run_id,
            paper_doi=paper_doi or "n/a",
            accession=accession,
            claims=claims_payload.get("claims", []),
            reruns=reruns,
            noises=noises,
        ).to_dict()
        # Stamp golden delta context for the headline row.
        golden = _load_golden_delta()
        scorecard["golden_delta"] = golden
        scorecard["pipeline_summary"] = summary
        scorecard["banner_amendment"] = claims_payload.get("banner_amendment")

        SCORECARDS[run_id] = scorecard
        # Persist for /runs/last_good replay (US-09).
        last_good_dir = RUNS_DIR / "last_good"
        last_good_dir.mkdir(parents=True, exist_ok=True)
        (last_good_dir / "scorecard.json").write_text(json.dumps(scorecard, indent=2))
        (last_good_dir / "run_id.txt").write_text(run_id)

        emit({"stage": "scorecard", "status": "ok", "detail": {"run_id": run_id, "headline_red": scorecard.get("headline_red_row_id")}})
    except Exception as e:  # noqa: BLE001
        emit({"stage": "pipeline", "status": "failed", "detail": {"error": repr(e)}})
        emit({"stage": "pipeline.degraded", "status": "ok", "detail": {"replay_available": (RUNS_DIR / "last_good" / "scorecard.json").exists()}})
    finally:
        bus.close(run_id)


def _top_markers_from_uns(out_dir: Path, n: int = 5) -> list[str]:
    """Read processed.h5ad and return top N leiden cluster-0 markers by log2fc."""
    p = out_dir / "processed.h5ad"
    if not p.exists():
        return []
    a = ad.read_h5ad(p)
    if "rank_genes_groups" not in a.uns:
        return []
    res = a.uns["rank_genes_groups"]
    groups = list(res["names"].dtype.names) if hasattr(res["names"], "dtype") else []
    if not groups:
        return []
    g = groups[0]
    return list(np.asarray(res["names"][g])[:n])


def _load_golden_delta() -> dict | None:
    p = Path("tests/golden/mathys_expected_delta.json")
    if not p.exists():
        return None
    return json.loads(p.read_text())
