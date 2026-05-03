"""Demo-mode banner — exact-string copy required by US-08.

Do NOT edit BANNER_COPY without updating the unit test in tests/unit/test_banner.py.
"""

from __future__ import annotations

from dash import html
import dash_bootstrap_components as dbc


BANNER_COPY = (
    "Demo mode: GEO data, PDF layout, and Kiro claim extraction are pre-cached; "
    "Scanpy + harmonypy + pseudobulk DE pipeline is running live."
)


def banner(amendment: str | None = None) -> dbc.Alert:
    """Return the persistent demo-mode banner.

    `amendment` is appended verbatim if provided (US-08 R4 fallback path:
    'Live extraction unavailable — using cached claims.').
    """
    text = BANNER_COPY
    if amendment:
        text = f"{BANNER_COPY} {amendment}"
    return dbc.Alert(
        text,
        color="info",
        className="rs-demo-banner mb-3",
        dismissable=False,
        id="demo-banner",
    )
