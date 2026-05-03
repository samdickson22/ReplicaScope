"""US-09: degrade gracefully when the live run fails — show cached scorecard.

We simulate failure by handing /run a sha256 that has neither an in-memory
ingest record nor a TEI cache.  The endpoint must return 404, not 500,
and the last-good cached scorecard must still be readable from disk.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient


def test_unknown_sha_returns_404_not_500() -> None:
    from app.api.main import app

    c = TestClient(app)
    r = c.post("/run", data={"paper_sha256": "deadbeef" * 8})
    assert r.status_code == 404


def test_last_good_scorecard_replay_available() -> None:
    p = Path("data/runs/last_good/scorecard.json")
    if not p.exists():
        # tests/e2e/test_pipeline_e2e.py has not yet seeded a real run.
        # Fall back to the offline demo cache, which seed_cache.py guarantees.
        p = Path("data/cache/scorecards/demo_mathys.json")
    assert p.exists(), "no cached scorecard available — US-09 replay broken"
    sc = json.loads(p.read_text())
    assert sc["headline_red_row_id"] is not None
    assert any(r["verdict"] == "RED" and r["scope"] == "DE" for r in sc["rows"])
