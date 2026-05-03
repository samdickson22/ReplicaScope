"""End-to-end: ingest demo PDF → run pipeline → assert RED-row scorecard."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient


def test_demo_run_produces_red_de_row() -> None:
    from app.api.main import app  # late import for determinism env

    pdf_path = Path("data/papers/demo_paper.pdf")
    assert pdf_path.exists(), "run scripts/seed_cache.py first"
    pdf = pdf_path.read_bytes()

    c = TestClient(app)
    r = c.post("/ingest", files={"file": ("demo.pdf", pdf, "application/pdf")})
    assert r.status_code == 200
    sha = r.json()["sha256"]

    r = c.post("/run", data={"paper_sha256": sha})
    assert r.status_code == 200
    run_id = r.json()["run_id"]

    sc = None
    deadline = time.time() + 240
    while time.time() < deadline:
        events = c.get(f"/runs/{run_id}/events").json().get("events", [])
        if any(e.get("stage") == "scorecard" and e.get("status") == "ok" for e in events):
            sc = c.get("/scorecard", params={"run_id": run_id}).json()
            break
        if any(e.get("stage") == "pipeline.degraded" for e in events):
            raise AssertionError(f"pipeline degraded: {events[-3:]}")
        time.sleep(0.5)

    assert sc is not None, "pipeline never produced a scorecard"
    assert sc["headline_red_row_id"] == "C1"
    de_row = next(r for r in sc["rows"] if r["claim_id"] == "C1")
    assert de_row["scope"] == "DE"
    assert de_row["verdict"] == "RED"
    assert de_row["delta_ratio"] >= 5.0  # comfortably above the RED threshold
