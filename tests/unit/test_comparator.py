"""Comparator: metrics, bootstrap, verdict-thresholding, scorecard assembly."""

from __future__ import annotations

import math

from comparator.metrics import (
    cluster_count_delta,
    deg_count_delta,
    log2fc_delta,
    marker_overlap_jaccard,
)
from comparator.bootstrap import bootstrap_noise_floor
from comparator.verdict import build_scorecard, score_claim


def test_deg_count_delta_clamps_zero_pseudobulk() -> None:
    out = deg_count_delta(1000, 0)
    assert out["delta_ratio"] == 1000.0
    assert out["abs_delta"] == 1000


def test_deg_count_delta_normal() -> None:
    out = deg_count_delta(549, 1)
    assert out["delta_ratio"] == 549.0


def test_cluster_count_delta_signed() -> None:
    assert cluster_count_delta(8, 6)["delta"] == -2


def test_marker_overlap_case_insensitive() -> None:
    overlap = marker_overlap_jaccard(["FOXP3", "CD4"], ["foxp3", "cd8"])
    assert math.isclose(overlap, 1 / 3)


def test_log2fc_sign_flip_detected() -> None:
    out = log2fc_delta(1.5, -1.2)
    assert out["sign_flip"] is True


def test_bootstrap_noise_floor_deterministic() -> None:
    a = bootstrap_noise_floor([0.1, 0.0, -0.1, 0.05, -0.05], n_resamples=200, seed=0)
    b = bootstrap_noise_floor([0.1, 0.0, -0.1, 0.05, -0.05], n_resamples=200, seed=0)
    assert a == b


def test_score_claim_red_threshold() -> None:
    claim = {"id": "C-001", "scope": "DE", "text": "...", "paper_value": 549}
    rerun = {"naive": 100, "pseudobulk": 1}
    noise = {"p5": 0.0, "p50": 0.05, "p95": 0.1, "n": 100}
    v = score_claim(claim, rerun, noise)
    assert v.verdict == "RED"


def test_build_scorecard_marks_first_de_red_as_headline() -> None:
    claims = [
        {"id": "C-001", "scope": "cluster_count", "text": "8 clusters", "paper_value": 8},
        {"id": "C-002", "scope": "DE", "text": "549 DEGs", "paper_value": 549},
    ]
    reruns = {
        "C-001": {"our_clusters": 8},
        "C-002": {"naive": 200, "pseudobulk": 1},
    }
    noise = {"p5": 0.0, "p50": 0.05, "p95": 0.1, "n": 100}
    sc = build_scorecard(
        run_id="r1", paper_doi="x", accession="GSE157827",
        claims=claims, reruns=reruns, noises={"DE": noise, "cluster_count": noise},
    )
    d = sc.to_dict()
    assert d["headline_red_row_id"] == "C-002"


def test_log2fc_delta_handles_range_string() -> None:
    """Claude sometimes returns paper_value as a range like '0.3-0.8 log2FC'."""
    out = log2fc_delta("0.3-0.8 log2FC", 0.0)
    assert math.isclose(out["paper"], 0.55)
    assert math.isclose(out["abs_delta"], 0.55)


def test_log2fc_delta_handles_eq_annotation() -> None:
    out = log2fc_delta("p<0.05, FC=-1.2", 0.0)
    assert math.isclose(out["paper"], -1.2)


def test_log2fc_delta_handles_unparseable_string() -> None:
    out = log2fc_delta("not reported", 0.0)
    assert out["paper"] == 0.0


def test_log2fc_delta_handles_none() -> None:
    out = log2fc_delta(None, 0.0)
    assert out["paper"] == 0.0
