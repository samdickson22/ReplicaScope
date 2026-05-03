"""Determinism env-var setup. Imported FIRST in run_scanpy and friends."""

from __future__ import annotations

import os


def _set_env(key: str, value: str) -> None:
    """Only set if not already set, so callers can override for debugging."""
    os.environ.setdefault(key, value)


def apply_determinism_env() -> dict[str, str]:
    """Pin BLAS thread pools and return the env vars we touched.

    Must be called BEFORE numpy/scipy/scanpy import for the thread pinning to
    take effect.
    """
    pins = {
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "VECLIB_MAXIMUM_THREADS": "1",
        "NUMEXPR_NUM_THREADS": "1",
    }
    for k, v in pins.items():
        _set_env(k, v)
    return pins


def assert_determinism_env() -> None:
    """Raise if thread pinning is not in place. Used in tests/conftest.py."""
    expected = ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"]
    missing = [k for k in expected if os.environ.get(k) != "1"]
    if missing:
        raise RuntimeError(
            f"Determinism env vars not pinned: {missing}. "
            "Call apply_determinism_env() before importing numpy/scanpy."
        )
