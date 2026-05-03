"""Percentile bootstrap noise-floor for delta metrics.

The verdict thresholding compares observed |delta| against this noise band.
RED = |delta| > 5x noise_p95.
"""

from __future__ import annotations

import numpy as np


def bootstrap_noise_floor(
    values: np.ndarray | list[float],
    n_resamples: int = 1000,
    statistic: str = "std",
    seed: int = 0,
) -> dict:
    """Return percentile-bootstrap noise band on a vector of replicate deltas.

    Parameters
    ----------
    values : 1-D array of replicate deltas (e.g. abs(log2fc_replicate_i - mean))
    n_resamples : bootstrap draws (default 1000)
    statistic : "std" | "mean_abs"
    seed : RNG seed (default 0 for determinism)
    """
    arr = np.asarray(values, dtype=float).ravel()
    if arr.size == 0:
        return {"p5": 0.0, "p50": 0.0, "p95": 0.0, "n": 0, "statistic": statistic}

    rng = np.random.default_rng(seed)
    stats = np.empty(n_resamples)
    for i in range(n_resamples):
        idx = rng.integers(0, arr.size, size=arr.size)
        sample = arr[idx]
        if statistic == "std":
            stats[i] = float(np.std(sample, ddof=0))
        elif statistic == "mean_abs":
            stats[i] = float(np.mean(np.abs(sample)))
        else:
            raise ValueError(f"unknown statistic: {statistic!r}")

    return {
        "p5": float(np.percentile(stats, 5)),
        "p50": float(np.percentile(stats, 50)),
        "p95": float(np.percentile(stats, 95)),
        "n": int(arr.size),
        "statistic": statistic,
    }
