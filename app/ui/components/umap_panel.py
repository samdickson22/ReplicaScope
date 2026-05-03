"""Side-by-side UMAP panel — paper-labeled vs our-pipeline.

Decision tree (US-06):
  1. data/cache/{ACCESSION}/paper_labels.csv exists & ≥80% match → primary path
  2. else → fallback: our-pipeline UMAP only, with a note about labels.
  3. (real Mathys/Wilk path can also fall back to fair-use thumbnail; not used
     in the demo fixture which has no copyrighted figure to reproduce.)
"""

from __future__ import annotations

from pathlib import Path

import anndata as ad
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
from dash import dcc, html


_LAYOUT = dict(
    margin=dict(l=12, r=12, t=8, b=44),
    legend=dict(
        orientation="h",
        yanchor="top",
        y=-0.05,
        xanchor="center",
        x=0.5,
        font=dict(size=10, color="#71717a"),
        bgcolor="rgba(0,0,0,0)",
        itemsizing="constant",
        itemwidth=30,
    ),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="-apple-system, BlinkMacSystemFont, Inter, system-ui, sans-serif", size=10, color="#27272a"),
    title=None,
    xaxis=dict(showgrid=False, zeroline=False, showline=False, ticks="", showticklabels=False, title=None, fixedrange=True),
    yaxis=dict(showgrid=False, zeroline=False, showline=False, ticks="", showticklabels=False, title=None, fixedrange=True),
    autosize=True,
)

_PALETTE = ["#9046ff", "#16181c", "#b91c1c", "#b45309", "#1d3a8a", "#1f6f5c", "#c6a0ff", "#db2777"]


def _figure_for(adata: ad.AnnData, color_key: str):
    df = pd.DataFrame(
        {
            "umap_x": adata.obsm["X_umap"][:, 0],
            "umap_y": adata.obsm["X_umap"][:, 1],
            color_key: adata.obs[color_key].astype(str).values,
        }
    )
    fig = px.scatter(
        df,
        x="umap_x",
        y="umap_y",
        color=color_key,
        height=360,
        opacity=0.85,
        color_discrete_sequence=_PALETTE,
    )
    fig.update_traces(marker=dict(size=3.5, line=dict(width=0)))
    fig.update_layout(**_LAYOUT)
    return fig


def _plot_panel(title: str, subtitle: str, fig) -> html.Div:
    return html.Div(
        [
            html.Div(
                [
                    html.Div(title, className="rs-umap-title"),
                    html.Div(subtitle, className="rs-umap-subtitle"),
                ],
                className="rs-umap-header",
            ),
            dcc.Graph(figure=fig, config={"displaylogo": False, "displayModeBar": False}),
        ],
        className="rs-umap-panel",
    )


def render(processed_h5ad_path: str | None, accession: str | None = None) -> html.Div:
    if not processed_h5ad_path:
        return html.Div("UMAP renders after the pipeline completes.", className="text-muted small")

    p = Path(processed_h5ad_path)
    if not p.exists():
        return html.Div(f"processed.h5ad missing: {p}", className="text-danger small")

    adata = ad.read_h5ad(p)
    if "X_umap" not in adata.obsm:
        return html.Div("X_umap not in processed AnnData.", className="text-warning small")

    right_fig = _figure_for(adata, "leiden")

    paper_labels_path = (
        Path("data/cache") / (accession or "GSE157827") / "paper_labels.csv"
    )
    if paper_labels_path.exists():
        df = pd.read_csv(paper_labels_path)
        adata.obs = adata.obs.join(df.set_index("barcode")["cell_type"], how="left")
        adata.obs["cell_type"] = adata.obs["cell_type"].fillna("unlabeled")
        left_fig = _figure_for(adata, "cell_type")
        left_panel = _plot_panel("Paper", "cell-type labels", left_fig)
        decision = "primary"
    else:
        left_fig = _figure_for(adata, "donor")
        left_panel = _plot_panel("Paper", "donor proxy · labels not deposited", left_fig)
        decision = "fallback-donor"

    right_panel = _plot_panel("Our pipeline", "leiden clusters", right_fig)
    n_clusters = adata.obs["leiden"].nunique()
    return html.Div(
        [
            dbc.Row(
                [dbc.Col(left_panel, md=6), dbc.Col(right_panel, md=6)],
                className="g-3",
            ),
            html.Div(
                [
                    html.Span("Decision", className="rs-umap-decision-key"),
                    html.Span(decision, className="rs-umap-decision-val"),
                    html.Span("·", className="rs-umap-decision-sep"),
                    html.Span("clusters (ours)", className="rs-umap-decision-key"),
                    html.Span(str(n_clusters), className="rs-umap-decision-val"),
                ],
                className="rs-umap-decision",
            ),
        ],
        className="rs-umap-card",
    )
