"""Streaming trace panel — vertical stage stepper."""

from __future__ import annotations

from dash import html


_STATUS_CLASS = {"started": "run", "ok": "ok", "failed": "fail"}


def _shorten(value: object) -> str:
    s = str(value)
    if len(s) > 14 and all(c in "0123456789abcdef" for c in s.lower()):
        return s[:10] + "…"
    if len(s) > 28:
        return s[:24] + "…"
    return s


def _stage_node(ev: dict) -> html.Div:
    stage = ev.get("stage", "?")
    status = ev.get("status", "?")
    cls = _STATUS_CLASS.get(status, "run")
    detail = ev.get("detail") or {}
    detail_text = ", ".join(f"{k}={_shorten(v)}" for k, v in detail.items())
    return html.Div(
        [
            html.Span(className=f"rs-stage-dot {cls}"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Span(stage, className="rs-stage-name"),
                            html.Span(status, className=f"rs-stage-status {cls}"),
                        ]
                    ),
                    html.Span(detail_text, className="rs-stage-detail")
                    if detail_text
                    else None,
                ]
            ),
        ],
        className="rs-stage",
    )


def render(events: list[dict] | None) -> html.Div:
    events = events or []
    if not events:
        return html.Div(
            "Pipeline is idle. Stages will stream here.",
            className="rs-trace-empty",
        )
    return html.Div([_stage_node(ev) for ev in events[-200:]])
