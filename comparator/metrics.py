"""Per-claim delta computations."""

from __future__ import annotations

import re
from collections.abc import Iterable


_RANGE_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*[-–]\s*(-?\d+(?:\.\d+)?)")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def _coerce_log2fc(value: float | int | str | None) -> float:
    """Coerce a paper-reported log2FC into a float.

    Claude returns mixed shapes: bare numbers, ranges ("0.3-0.8 log2FC"), and
    annotated values ("p<0.05, FC=-1.2"). We take the midpoint of an explicit
    numeric range first, the value following an `=` second, the last number
    otherwise, and fall back to 0.0 if nothing parses.
    """
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value)
    rng = _RANGE_RE.search(s)
    if rng:
        return (float(rng.group(1)) + float(rng.group(2))) / 2.0
    eq = re.search(r"=\s*(-?\d+(?:\.\d+)?)", s)
    if eq:
        return float(eq.group(1))
    nums = _NUM_RE.findall(s)
    if not nums:
        return 0.0
    return float(nums[-1])


def deg_count_delta(naive_count: int, pseudobulk_count: int) -> dict:
    """Return the naive-vs-pseudobulk DEG count collapse.

    `delta_ratio` is the headline RED-row number. We clamp the denominator at 1
    so an entirely-collapsed pseudobulk (zero DEGs) produces a finite (large)
    ratio rather than ``inf``.
    """
    safe_pb = max(pseudobulk_count, 1)
    return {
        "naive": int(naive_count),
        "pseudobulk": int(pseudobulk_count),
        "delta_ratio": float(naive_count) / float(safe_pb),
        "abs_delta": int(naive_count) - int(pseudobulk_count),
    }


def cluster_count_delta(paper_clusters: int, our_clusters: int) -> dict:
    return {
        "paper": int(paper_clusters),
        "ours": int(our_clusters),
        "delta": int(our_clusters) - int(paper_clusters),
    }


def marker_overlap_jaccard(
    paper_markers: Iterable[str],
    our_markers: Iterable[str],
) -> float:
    """Symmetric Jaccard on two marker-gene sets.

    Empty ∪ → 0.0 (NOT NaN), so the comparator can render this cell.
    """
    a = {m.strip().upper() for m in paper_markers if m and m.strip()}
    b = {m.strip().upper() for m in our_markers if m and m.strip()}
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def log2fc_delta(paper_log2fc: float | int | str | None, our_log2fc: float) -> dict:
    paper = _coerce_log2fc(paper_log2fc)
    ours = float(our_log2fc)
    return {
        "paper": paper,
        "ours": ours,
        "abs_delta": abs(ours - paper),
        "sign_flip": (paper * ours) < 0,
    }
