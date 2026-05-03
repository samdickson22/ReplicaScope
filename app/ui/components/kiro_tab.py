"""How this was built — Kiro tab. Reads .kiro/manifest.json + raw files."""

from __future__ import annotations

import json
from pathlib import Path

import dash_bootstrap_components as dbc
from dash import dcc, html


MANIFEST_PATH = Path(".kiro/manifest.json")


def _node(label: str, file_path: str) -> dbc.ListGroupItem:
    return dbc.ListGroupItem(
        [
            html.Span(label, className="me-2 fw-bold"),
            html.Code(file_path),
        ],
        action=True,
        id={"type": "kiro-node", "path": file_path},
        n_clicks=0,
        className="rs-kiro-node",
    )


def _default_preview(manifest: dict) -> list:
    specs = manifest.get("specs", [])
    if not specs:
        return [
            html.Div(
                "Select a spec, steering doc, hook, or MCP config",
                className="rs-kiro-file-empty",
            )
        ]
    first = specs[0]
    file_path = first["file"]
    p = Path(file_path)
    if not p.exists():
        return [
            html.Div(
                "Select a spec, steering doc, hook, or MCP config",
                className="rs-kiro-file-empty",
            )
        ]
    text = p.read_text()
    line_count = text.count("\n") + 1
    return [
        html.Div(
            [
                html.Span(p.name, className="rs-kiro-file-name"),
                html.Span(f"{line_count} lines", className="rs-kiro-file-stat"),
            ],
            className="rs-kiro-file-bar",
        ),
        html.Pre(text, className="rs-kiro-file-body"),
    ]


def render() -> html.Div:
    if not MANIFEST_PATH.exists():
        return html.Div(
            "manifest.json not generated. Run scripts/build_kiro_manifest.py.",
            className="text-warning",
        )
    manifest = json.loads(MANIFEST_PATH.read_text())
    counts = manifest.get("counts", {})
    header = html.Div(
        html.Span(
            [
                html.B(str(counts.get("specs", 0))), " specs · ",
                html.B(str(counts.get("steering", 0))), " steering · ",
                html.B(str(counts.get("hooks", 0))), " hooks · ",
                html.B(str(counts.get("mcp", 0))), " MCP",
            ],
            className="rs-kiro-counts",
        ),
        className="mb-3",
    )

    sections = []
    for kind, label in [
        ("specs", "Specs · .kiro/specs"),
        ("steering", "Steering · .kiro/steering"),
        ("hooks", "Hooks · .kiro/hooks"),
        ("mcp", "MCP · .kiro/mcp"),
    ]:
        nodes = [_node(item["title"], item["file"]) for item in manifest.get(kind, [])]
        sections.append(html.H6(label, className="rs-kiro-section-h"))
        sections.append(dbc.ListGroup(nodes, flush=True))

    body = dbc.Row(
        [
            dbc.Col(sections, md=5),
            dbc.Col(
                dcc.Loading(
                    html.Div(
                        [
                            html.Div(
                                [
                                    html.Span("Source preview", className="rs-kiro-preview-eyebrow"),
                                    html.Span(
                                        "Select a spec, steering doc, hook, or MCP config",
                                        className="rs-kiro-preview-hint",
                                    ),
                                ],
                                className="rs-kiro-preview-header",
                            ),
                            html.Div(
                                _default_preview(manifest),
                                id="kiro-file-view",
                                className="rs-kiro-file",
                            ),
                        ],
                        className="rs-kiro-preview",
                    ),
                    type="dot",
                ),
                md=7,
            ),
        ],
        className="g-3",
    )

    return html.Div([header, body])
