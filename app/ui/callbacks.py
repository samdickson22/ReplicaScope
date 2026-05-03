"""Dash callbacks — SSE-style polling for status and scorecard, file viewer."""

from __future__ import annotations

import base64
import json
from pathlib import Path
from urllib.parse import parse_qs

import httpx
from dash import ALL, Input, Output, State, callback, ctx, html, no_update

from app.ui.components.scorecard import render as render_scorecard
from app.ui.components.trace_panel import render as render_trace
from app.ui.components.umap_panel import render as render_umap


@callback(
    Output("ingest-status", "children", allow_duplicate=True),
    Output("run-state", "data", allow_duplicate=True),
    Output("run-btn", "disabled", allow_duplicate=True),
    Input("url", "search"),
    State("run-state", "data"),
    prevent_initial_call="initial_duplicate",
)
def seed_from_url(search: str | None, run_state: dict):
    """Pre-seed run-state from `?sha=...` so headless drivers can skip the OS file picker.

    Mirrors the post-upload state without invoking the file-input dropzone.
    """
    if not search:
        return no_update, no_update, no_update
    qs = parse_qs(search.lstrip("?"))
    sha_list = qs.get("sha")
    if not sha_list:
        return no_update, no_update, no_update
    sha = sha_list[0]
    new_state = dict(run_state or {})
    new_state["ingest"] = {"sha256": sha, "title": "(seeded via URL)"}
    chip = html.Div(
        [
            html.Span("loaded", className="rs-status-chip-tag"),
            html.Span("sha ", className="rs-status-chip-key"),
            html.Span(sha[:10], className="rs-status-chip-val"),
        ],
        className="rs-status-chip",
    )
    return chip, new_state, False


@callback(
    Output("ingest-status", "children"),
    Output("run-state", "data"),
    Output("run-btn", "disabled"),
    Input("pdf-upload", "contents"),
    State("pdf-upload", "filename"),
    State("api-base", "data"),
    State("run-state", "data"),
    prevent_initial_call=True,
)
def on_upload(contents: str | None, filename: str | None, api_base: str, run_state: dict):
    if not contents:
        return no_update, no_update, no_update
    _, b64 = contents.split(",", 1)
    pdf_bytes = base64.b64decode(b64)
    try:
        r = httpx.post(
            f"{api_base}/ingest",
            files={"file": (filename or "paper.pdf", pdf_bytes, "application/pdf")},
            timeout=30.0,
        )
        r.raise_for_status()
        ingest = r.json()
    except Exception as e:
        return f"Ingest failed: {e}", run_state, True
    new_state = dict(run_state or {})
    new_state["ingest"] = ingest
    return f"Ingested {filename} (sha256={ingest.get('sha256','?')[:12]}…).", new_state, False  # noqa: RUF001


@callback(
    Output("run-state", "data", allow_duplicate=True),
    Output("poll-status", "disabled"),
    Output("poll-scorecard", "disabled"),
    Input("run-btn", "n_clicks"),
    State("api-base", "data"),
    State("run-state", "data"),
    prevent_initial_call=True,
)
def on_run(n_clicks: int | None, api_base: str, run_state: dict):
    if not n_clicks or not run_state or "ingest" not in run_state:
        return no_update, no_update, no_update
    sha = run_state["ingest"]["sha256"]
    r = httpx.post(f"{api_base}/run", data={"paper_sha256": sha}, timeout=30.0)
    r.raise_for_status()
    body = r.json()
    new_state = dict(run_state)
    new_state["run_id"] = body["run_id"]
    return new_state, False, False


@callback(
    Output("events-state", "data"),
    Output("trace-panel", "children"),
    Output("umap-panel", "children"),
    Input("poll-status", "n_intervals"),
    State("api-base", "data"),
    State("run-state", "data"),
    State("events-state", "data"),
    prevent_initial_call=True,
)
def poll_status(_n: int, api_base: str, run_state: dict, events: list[dict] | None):
    if not run_state or "run_id" not in run_state:
        return no_update, no_update, no_update
    run_id = run_state["run_id"]
    try:
        r = httpx.get(f"{api_base}/runs/{run_id}/events", timeout=5.0)
        r.raise_for_status()
        events = r.json().get("events", []) or []
    except Exception:
        return no_update, no_update, no_update
    processed_path = None
    umap_done = any(ev.get("stage") == "umap" and ev.get("status") == "ok" for ev in events)
    if umap_done:
        try:
            pr = httpx.get(f"{api_base}/runs/{run_id}/processed", timeout=5.0)
            if pr.status_code == 200:
                processed_path = pr.json().get("path")
        except Exception:
            processed_path = None
    accession = (run_state.get("ingest") or {}).get("accession") or "GSE157827"
    umap = render_umap(processed_path, accession=accession)
    return events, render_trace(events), umap


@callback(
    Output("scorecard-panel", "children"),
    Input("poll-scorecard", "n_intervals"),
    State("api-base", "data"),
    State("run-state", "data"),
    prevent_initial_call=True,
)
def poll_scorecard(_n: int, api_base: str, run_state: dict):
    if not run_state or "run_id" not in run_state:
        return no_update
    run_id = run_state["run_id"]
    try:
        r = httpx.get(f"{api_base}/scorecard", params={"run_id": run_id}, timeout=5.0)
        if r.status_code == 404:
            return no_update
        r.raise_for_status()
        sc = r.json()
    except Exception:
        return no_update
    return render_scorecard(sc)


@callback(
    Output("kiro-file-view", "children"),
    Input({"type": "kiro-node", "path": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def on_kiro_node(_clicks: list[int]):
    triggered = ctx.triggered_id
    if not triggered or not isinstance(triggered, dict):
        return no_update
    path = triggered.get("path")
    if not path:
        return no_update
    p = Path(path)
    if not p.exists():
        return html.Div(f"missing: {path}", className="rs-kiro-file-missing")
    text = p.read_text()
    if p.suffix == ".json":
        try:
            text = json.dumps(json.loads(text), indent=2)
        except json.JSONDecodeError:
            pass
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
