"""Scorecard renderer — claim cards with hero RED-row headline."""

from __future__ import annotations

from dash import html
import dash_bootstrap_components as dbc


VERDICT_CLASS = {"RED": "red", "YELLOW": "yellow", "GREEN": "green"}


def _delta_text(row: dict) -> str:
    if row.get("delta_ratio") is not None:
        return f"{row['delta_ratio']:.1f}×"
    if row.get("delta") is not None:
        d = row["delta"]
        sign = "+" if isinstance(d, (int, float)) and d > 0 else ""
        return f"{sign}{d}"
    return "—"


def _claim_card(row: dict, is_headline: bool) -> html.Div:
    verdict = row.get("verdict", "")
    color = VERDICT_CLASS.get(verdict, "")
    cls = f"rs-claim {color}"
    if is_headline and verdict == "RED":
        cls += " headline"

    paper = str(row.get("paper_value", "")) or "—"
    naive = str(row.get("our_naive", "")) or "—"
    pb = str(row.get("our_pseudobulk", "")) or "—"

    return html.Div(
        [
            html.Div(row["claim_id"], className="rs-claim-id"),
            html.Div(
                [
                    html.Div(row["claim_text"], className="rs-claim-text"),
                    html.Div(
                        [
                            html.Span([html.B(row.get("scope", "")), " scope"]),
                            html.Span(["paper ", html.B(paper)]),
                            html.Span(["naive ", html.B(naive)]),
                            html.Span(["pseudobulk ", html.B(pb)]),
                        ],
                        className="rs-claim-meta",
                    ),
                ],
                className="rs-claim-body",
            ),
            html.Div(
                [
                    html.Div(_delta_text(row), className="rs-claim-delta"),
                    html.Span(verdict, className=f"rs-verdict-pill {color}"),
                ],
                className="rs-claim-right",
            ),
        ],
        className=cls,
    )


def render(scorecard: dict | None) -> html.Div:
    if not scorecard:
        return html.Div(
            [
                "Scorecard renders after the pipeline runs.",
                html.Span(
                    "Drop a paper or seed via URL, then click Run replication.",
                    className="rs-empty-hint",
                ),
            ],
            className="rs-scorecard-empty",
        )

    rows = scorecard.get("rows", [])
    headline = scorecard.get("headline_red_row_id")
    golden = scorecard.get("golden_delta") or {}

    blocks: list = []
    if golden and headline:
        ratio = golden.get("delta_ratio")
        spread = golden.get("spread_fraction")
        if ratio is not None:
            spread_txt = (
                f"; spread {spread * 100:.1f}% across {len(golden.get('all_runs', []))} cold runs"
                if spread is not None and golden.get("all_runs")
                else ""
            )
            blocks.append(
                dbc.Alert(
                    [
                        html.Strong("Headline finding"),
                        f"Naive per-cell Wilcoxon vs donor-level pseudobulk on a sha256-pinned "
                        f"subsample yields a directional collapse of {ratio:.1f}×{spread_txt} "
                        f"(golden tolerance ±{golden.get('tolerance_pct', 5)}%).",
                    ],
                    color="dark",
                    className="rs-context-note",
                )
            )

    grid = html.Div(
        [_claim_card(r, r["claim_id"] == headline) for r in rows],
        className="rs-claim-grid",
    )
    blocks.append(grid)
    return html.Div(blocks)
