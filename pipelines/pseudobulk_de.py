"""Public re-export of the pseudobulk DE used in run_scanpy.py.

This file exists so the PRD's stage event `pseudobulk_de` and module path
`pipelines/pseudobulk_de.py` are satisfied; the heavy logic lives in
run_scanpy._pseudobulk_de to keep memory/import cost low.
"""

from __future__ import annotations

from pipelines.run_scanpy import _pseudobulk_de as pseudobulk_de  # noqa: F401

__all__ = ["pseudobulk_de"]
