"""Shared pytest fixtures + the determinism env guard.

Thread-pinning env vars must be set BEFORE numpy is imported.  We apply
them in an autouse fixture and assert them on every test.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from pipelines._determinism import apply_determinism_env, assert_determinism_env


@pytest.fixture(autouse=True)
def _determinism_guard() -> None:
    apply_determinism_env()
    assert_determinism_env()


@pytest.fixture
def repo_root() -> Path:
    return _ROOT
