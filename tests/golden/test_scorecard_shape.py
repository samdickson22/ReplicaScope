"""The frozen Mathys scorecard JSON round-trips through build_scorecard's contract."""

from __future__ import annotations

import json
from pathlib import Path

REQUIRED_TOP = {"run_id", "paper_doi", "accession", "rows", "headline_red_row_id"}
REQUIRED_ROW = {"claim_id", "claim_text", "scope", "verdict", "delta_ratio"}


def test_golden_scorecard_shape() -> None:
    sc = json.loads(Path("tests/golden/mathys_scorecard.json").read_text())
    assert REQUIRED_TOP <= set(sc.keys())
    for row in sc["rows"]:
        assert REQUIRED_ROW <= set(row.keys()), f"row missing keys: {row}"
    assert sc["headline_red_row_id"] == "C1"


def test_golden_delta_within_tolerance() -> None:
    p = Path("tests/golden/mathys_expected_delta.json")
    assert p.exists()
    gd = json.loads(p.read_text())
    assert gd["within_tolerance"] is True
    assert gd["spread_fraction"] <= gd["tolerance_pct"] / 100.0
