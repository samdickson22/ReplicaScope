"""Verdict logic: claim + rerun → RED / YELLOW / GREEN row."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Literal

from comparator.metrics import (
    deg_count_delta,
    cluster_count_delta,
    marker_overlap_jaccard,
    log2fc_delta,
)

VerdictTag = Literal["RED", "YELLOW", "GREEN"]


@dataclass
class Verdict:
    claim_id: str
    claim_text: str
    scope: str
    paper_value: float | int | str | None
    our_naive: float | int | str | None
    our_pseudobulk: float | int | str | None
    delta: float | int | None
    delta_ratio: float | None
    verdict: VerdictTag
    bootstrap_noise: dict
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Scorecard:
    run_id: str
    paper_doi: str
    accession: str
    rows: list[Verdict] = field(default_factory=list)
    headline_red_row_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "paper_doi": self.paper_doi,
            "accession": self.accession,
            "rows": [r.to_dict() for r in self.rows],
            "headline_red_row_id": self.headline_red_row_id,
        }


# RED if observed delta exceeds RED_MULT * noise_p95.
# YELLOW if it exceeds YELLOW_MULT * noise_p95.
# Else GREEN.
RED_MULT = 5.0
YELLOW_MULT = 2.0


def _verdict_from_delta(observed: float, noise_p95: float) -> VerdictTag:
    if noise_p95 <= 0.0:
        # Defensive: no noise floor available → fall back to magnitude bands.
        if observed >= 5.0:
            return "RED"
        if observed >= 2.0:
            return "YELLOW"
        return "GREEN"
    if observed > RED_MULT * noise_p95:
        return "RED"
    if observed > YELLOW_MULT * noise_p95:
        return "YELLOW"
    return "GREEN"


def score_claim(claim: dict, rerun: dict, noise: dict) -> Verdict:
    """Score one claim against pipeline rerun outputs.

    `claim`  schema: {id, text, scope, paper_value, target_cell_type?, expected_direction?}
    `rerun`  schema: {naive, pseudobulk, our_log2fc?, our_markers?, our_clusters?}
    `noise`  schema: bootstrap_noise_floor() output
    """
    scope = claim.get("scope", "")
    cid = claim.get("id", "?")
    text = claim.get("text", "")

    if scope == "DE":
        d = deg_count_delta(rerun["naive"], rerun["pseudobulk"])
        observed = d["delta_ratio"]
        v = _verdict_from_delta(observed, noise.get("p95", 0.0))
        return Verdict(
            claim_id=cid,
            claim_text=text,
            scope=scope,
            paper_value=claim.get("paper_value"),
            our_naive=d["naive"],
            our_pseudobulk=d["pseudobulk"],
            delta=d["abs_delta"],
            delta_ratio=d["delta_ratio"],
            verdict=v,
            bootstrap_noise=noise,
            notes=f"naive={d['naive']} pseudobulk={d['pseudobulk']} ratio={d['delta_ratio']:.1f}x",
        )

    if scope == "cluster_count":
        d = cluster_count_delta(claim["paper_value"], rerun.get("our_clusters", 0))
        observed = abs(d["delta"])
        v = _verdict_from_delta(float(observed), noise.get("p95", 0.0))
        return Verdict(
            claim_id=cid,
            claim_text=text,
            scope=scope,
            paper_value=d["paper"],
            our_naive=None,
            our_pseudobulk=d["ours"],
            delta=d["delta"],
            delta_ratio=None,
            verdict=v,
            bootstrap_noise=noise,
            notes=f"paper={d['paper']} ours={d['ours']}",
        )

    if scope == "marker":
        paper_markers = claim.get("paper_value") or []
        if isinstance(paper_markers, str):
            paper_markers = [m.strip() for m in paper_markers.split(",")]
        jacc = marker_overlap_jaccard(paper_markers, rerun.get("our_markers", []))
        # Map "low jaccard = bad replication" → RED if < 0.2, YELLOW if < 0.5, else GREEN
        if jacc < 0.2:
            v: VerdictTag = "RED"
        elif jacc < 0.5:
            v = "YELLOW"
        else:
            v = "GREEN"
        return Verdict(
            claim_id=cid,
            claim_text=text,
            scope=scope,
            paper_value=", ".join(paper_markers),
            our_naive=None,
            our_pseudobulk=", ".join(rerun.get("our_markers", [])[:5]),
            delta=jacc,
            delta_ratio=None,
            verdict=v,
            bootstrap_noise=noise,
            notes=f"jaccard={jacc:.2f}",
        )

    if scope == "effect_size":
        d = log2fc_delta(claim["paper_value"], rerun.get("our_log2fc", 0.0))
        v = _verdict_from_delta(d["abs_delta"], noise.get("p95", 0.0))
        if d["sign_flip"]:
            v = "RED"
        return Verdict(
            claim_id=cid,
            claim_text=text,
            scope=scope,
            paper_value=d["paper"],
            our_naive=None,
            our_pseudobulk=d["ours"],
            delta=d["abs_delta"],
            delta_ratio=None,
            verdict=v,
            bootstrap_noise=noise,
            notes="sign-flip" if d["sign_flip"] else f"|Δlog2FC|={d['abs_delta']:.2f}",
        )

    # Unknown scope → YELLOW with a clear note rather than crash.
    return Verdict(
        claim_id=cid,
        claim_text=text,
        scope=scope,
        paper_value=claim.get("paper_value"),
        our_naive=None,
        our_pseudobulk=None,
        delta=None,
        delta_ratio=None,
        verdict="YELLOW",
        bootstrap_noise=noise,
        notes=f"unknown scope {scope!r}",
    )


def build_scorecard(
    run_id: str,
    paper_doi: str,
    accession: str,
    claims: list[dict],
    reruns: dict[str, dict],
    noises: dict[str, dict],
) -> Scorecard:
    """Assemble a Scorecard from claims + per-claim rerun + per-scope noise."""
    sc = Scorecard(run_id=run_id, paper_doi=paper_doi, accession=accession)
    headline = None
    for claim in claims:
        cid = claim["id"]
        rerun = reruns.get(cid, {})
        noise = noises.get(claim.get("scope", ""), {"p95": 0.0})
        v = score_claim(claim, rerun, noise)
        sc.rows.append(v)
        if v.verdict == "RED" and v.scope == "DE" and headline is None:
            headline = v.claim_id
    sc.headline_red_row_id = headline
    return sc
