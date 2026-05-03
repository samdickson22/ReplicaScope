"""Dash entry point — two tabs, SSE-driven scorecard, Kiro narrative."""

from __future__ import annotations

import os

import dash
import dash_bootstrap_components as dbc

from app.ui.layout import build_layout
from app.ui import callbacks  # noqa: F401  (registers callbacks via decorators)


def create_app() -> dash.Dash:
    app = dash.Dash(
        __name__,
        title="ReplicaScope",
        external_stylesheets=[dbc.themes.FLATLY],
        suppress_callback_exceptions=True,
    )
    app.layout = build_layout()
    return app


app = create_app()
server = app.server  # for gunicorn / fly.io / etc.


if __name__ == "__main__":
    port = int(os.environ.get("DASH_PORT", "8050"))
    app.run(host="0.0.0.0", port=port, debug=False)
