"""ReplicaScope comparator: claim → rerun delta → verdict.

Pure-Python, dependency-light. No scanpy or anndata imports here so it can
be unit-tested without the heavy stack.
"""

from comparator.bootstrap import bootstrap_noise_floor
from comparator.metrics import (
    deg_count_delta,
    cluster_count_delta,
    marker_overlap_jaccard,
    log2fc_delta,
)
from comparator.verdict import Verdict, score_claim, build_scorecard

__all__ = [
    "bootstrap_noise_floor",
    "deg_count_delta",
    "cluster_count_delta",
    "marker_overlap_jaccard",
    "log2fc_delta",
    "Verdict",
    "score_claim",
    "build_scorecard",
]
