"""Top-level Dash layout: hero + two tabs (Run, How this was built)."""

from __future__ import annotations

import os

import dash_bootstrap_components as dbc
from dash import dcc, html

from app.ui.components.demo_banner import banner
from app.ui.components.kiro_tab import render as render_kiro_tab


API_BASE = os.environ.get("API_BASE", "http://localhost:8000")


def _hero() -> html.Div:
    return html.Div(
        [
            html.Div("R", className="rs-hero-mark"),
            html.Div(
                [
                    html.H1("ReplicaScope", className="rs-hero-title"),
                    html.Div(
                        [
                            "An ",
                            html.Span("open replication notebook", className="rs-hero-sub-em"),
                            " for biomedical single-cell claims",
                        ],
                        className="rs-hero-sub",
                    ),
                ]
            ),
            html.Div(
                [
                    html.Div("Volume 01 · Issue 03", className="rs-hero-meta-line"),
                    html.Div("Demo mode · live", className="rs-hero-meta-line"),
                ],
                className="rs-hero-meta",
            ),
        ],
        className="rs-hero",
    )


def _title(num: str, label: str) -> html.Span:
    return html.Span(
        [html.Span(num, className="rs-card-title-num"), label],
        className="rs-card-title",
    )


def _left_column() -> dbc.Col:
    return dbc.Col(
        [
            html.Div(
                [
                    html.Div(
                        [_title("01", "Paper")],
                        className="rs-card-header",
                    ),
                    dcc.Upload(
                        id="pdf-upload",
                        children=html.Div(
                            [
                                html.Span("↑", className="rs-upload-icon"),
                                "Drop a PDF, or ",
                                html.A("browse", className="rs-upload-link"),
                            ]
                        ),
                        multiple=False,
                        className="rs-upload",
                    ),
                    html.Div(id="ingest-status"),
                    dbc.Button("Run replication", id="run-btn", color="dark", disabled=True),
                ],
                className="rs-card",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            _title("02", "Pipeline"),
                            html.Span("Live trace", className="rs-card-meta"),
                        ],
                        className="rs-card-header",
                    ),
                    html.Div(id="trace-panel", className="rs-trace-wrap"),
                ],
                className="rs-card",
            ),
        ],
        md=4,
    )


def _scorecard_skeleton() -> html.Div:
    rows = []
    for label, text in [
        ("C1", "Microglial activation marker upregulated in AD"),
        ("C2", "Astrocyte cluster proportions shift across donors"),
        ("C3", "Pseudobulk DE recovers reported gene set"),
    ]:
        rows.append(
            html.Div(
                [
                    html.Span(label, className="rs-skel-claim-id"),
                    html.Span(text, className="rs-skel-claim-text"),
                    html.Span("pending", className="rs-skel-pending"),
                ],
                className="rs-skel-row",
            )
        )
    return html.Div(
        [
            html.Div(
                "Press Run replication to grade these claims",
                className="rs-skel-hint",
            ),
            html.Div(rows, className="rs-skel-rows"),
        ],
        className="rs-skel-scorecard",
    )


def _umap_skeleton() -> html.Div:
    return html.Div(
        [
            html.Div(
                [
                    html.Div("Paper", className="rs-umap-title"),
                    html.Div("cell-type labels", className="rs-umap-subtitle"),
                    html.Div(className="rs-skel-plot"),
                ],
                className="rs-umap-panel",
            ),
            html.Div(
                [
                    html.Div("Our pipeline", className="rs-umap-title"),
                    html.Div("leiden clusters", className="rs-umap-subtitle"),
                    html.Div(className="rs-skel-plot"),
                ],
                className="rs-umap-panel",
            ),
        ],
        className="rs-skel-umap",
    )


def _right_column() -> dbc.Col:
    return dbc.Col(
        [
            html.Div(
                [
                    html.Div(
                        [
                            _title("03", "Verdict scorecard"),
                            html.Span("Paper claims × our rerun", className="rs-card-meta"),
                        ],
                        className="rs-card-header",
                    ),
                    html.Div(_scorecard_skeleton(), id="scorecard-panel"),
                ],
                className="rs-card",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            _title("04", "Embedding"),
                            html.Span("Paper labels vs our pipeline", className="rs-card-meta"),
                        ],
                        className="rs-card-header",
                    ),
                    html.Div(_umap_skeleton(), id="umap-panel"),
                ],
                className="rs-card",
            ),
        ],
        md=8,
    )


def _run_tab() -> html.Div:
    return html.Div(
        [
            dbc.Row([_left_column(), _right_column()]),
            dcc.Store(id="run-state", data={}),
            dcc.Store(id="events-state", data=[]),
            dcc.Interval(id="poll-status", interval=1500, n_intervals=0, disabled=True),
            dcc.Interval(id="poll-scorecard", interval=2500, n_intervals=0, disabled=True),
            dcc.Store(id="api-base", data=API_BASE),
        ]
    )


def build_layout() -> html.Div:
    return dbc.Container(
        [
            dcc.Location(id="url", refresh=False),
            _hero(),
            banner(),
            dbc.Tabs(
                [
                    dbc.Tab(_run_tab(), label="Run", tab_id="tab-run"),
                    dbc.Tab(render_kiro_tab(), label="How this was built", tab_id="tab-kiro"),
                ],
                id="main-tabs",
                active_tab="tab-run",
            ),
        ],
        fluid=True,
        className="rs-root pb-5",
    )
