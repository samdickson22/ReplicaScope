"""US-08: the demo banner copy is byte-exact.  Drift this string and CI fails."""

from __future__ import annotations

from app.ui.components.demo_banner import BANNER_COPY, banner


EXPECTED = (
    "Demo mode: GEO data, PDF layout, and Kiro claim extraction are pre-cached; "
    "Scanpy + harmonypy + pseudobulk DE pipeline is running live."
)


def test_banner_copy_is_byte_exact() -> None:
    assert BANNER_COPY == EXPECTED


def test_banner_renders_dbc_alert() -> None:
    el = banner()
    # dbc.Alert renders children in .children
    assert el.children == EXPECTED


def test_banner_amendment_appended_verbatim() -> None:
    el = banner(amendment="Live extraction unavailable — using cached claims.")
    assert el.children == (
        EXPECTED + " Live extraction unavailable — using cached claims."
    )
