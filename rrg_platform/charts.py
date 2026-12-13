"""Plotly figures and table styling for the RRG platform."""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

# Categorical palette in fixed order. With more than eight series the hues are
# reused with a second encoding (dashed line + diamond head), and every tail is
# labelled with its ticker, so identity never depends on color alone.
PALETTE = ["#257de0", "#f47230", "#00b894", "#f2a600",
           "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
REFERENCE_COLOR = "#666666"

QUADRANT_FILL = {
    "Leading": "rgba(46,158,68,0.10)",
    "Weakening": "rgba(242,166,0,0.12)",
    "Lagging": "rgba(236,70,71,0.10)",
    "Improving": "rgba(37,125,224,0.10)",
}
QUADRANT_TEXT = {
    "Leading": "#2e7d3a",
    "Weakening": "#9a6d00",
    "Lagging": "#b3302f",
    "Improving": "#1f5fae",
}
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e6e6e6"


def series_style(i: int) -> dict:
    color = PALETTE[i % len(PALETTE)]
    second = i >= len(PALETTE)
    return {"color": color, "dash": "dash" if second else "solid",
            "symbol": "diamond" if second else "circle"}


def _axis_range(values, pad=0.15, minimum=1.5):
    dev = max(np.nanmax(np.abs(np.asarray(values) - 100)), minimum)
    dev *= 1 + pad
    return [100 - dev, 100 + dev]


def rrg_figure(tails: dict, names: dict, title: str, reference: str | None = None,
               height: int = 620) -> go.Figure:
    """Build an RRG chart.

    tails: {ticker: DataFrame[ratio, momentum]} (index = dates)
    names: {ticker: long name}
    reference: optional ticker drawn as a gray dashed reference tail.
    """
    fig = go.Figure()
    if not tails:
        fig.update_layout(title="No data", height=300)
        return fig

    all_r = np.concatenate([t["ratio"].values for t in tails.values()])
    all_m = np.concatenate([t["momentum"].values for t in tails.values()])
    xr, yr = _axis_range(all_r), _axis_range(all_m)

    # Quadrant backgrounds and corner labels
    quads = {
        "Improving": (xr[0], 100, 100, yr[1], "left", "top"),
        "Leading": (100, xr[1], 100, yr[1], "right", "top"),
        "Lagging": (xr[0], 100, yr[0], 100, "left", "bottom"),
        "Weakening": (100, xr[1], yr[0], 100, "right", "bottom"),
    }
    for q, (x0, x1, y0, y1, xa, ya) in quads.items():
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=y0, y1=y1, layer="below",
                      line_width=0, fillcolor=QUADRANT_FILL[q])
        fig.add_annotation(x=x0 if xa == "left" else x1, y=y1 if ya == "top" else y0,
                           text=f"<b>{q.upper()}</b>", showarrow=False,
                           xanchor=xa, yanchor=ya, xshift=8 if xa == "left" else -8,
                           yshift=-6 if ya == "top" else 6,
                           font=dict(size=13, color=QUADRANT_TEXT[q]))
    fig.add_hline(y=100, line=dict(color="#9a9a9a", width=1))
    fig.add_vline(x=100, line=dict(color="#9a9a9a", width=1))

    i = 0
    for tk, df in tails.items():
        is_ref = tk == reference
        if is_ref:
            style = {"color": REFERENCE_COLOR, "dash": "dot", "symbol": "square"}
            label = f"{tk} (sector)"
        else:
            style = series_style(i)
            i += 1
            label = tk
        n = len(df)
        sizes = [6] * (n - 1) + [13]
        opac = list(np.linspace(0.35, 0.9, max(n - 1, 1)))[: n - 1] + [1.0]
        dates = [d.strftime("%Y-%m-%d") for d in df.index]
        from rrg import quadrant  # local import keeps this module UI-only
        quads_txt = [quadrant(r, m) for r, m in zip(df["ratio"], df["momentum"])]
        fig.add_trace(go.Scatter(
            x=df["ratio"], y=df["momentum"], mode="lines+markers",
            name=f"{label} · {names.get(tk, '')}", legendgroup=tk,
            line=dict(color=style["color"], width=2, dash=style["dash"], shape="spline",
                      smoothing=0.6),
            marker=dict(size=sizes, opacity=opac, color=style["color"],
                        symbol=style["symbol"], line=dict(color="white", width=[0] * (n - 1) + [2])),
            customdata=np.column_stack([dates, quads_txt]),
            hovertemplate=(f"<b>{tk}</b> {names.get(tk, '')}<br>%{{customdata[0]}}"
                           "<br>RS-Ratio %{x:.2f}<br>RS-Momentum %{y:.2f}"
                           "<br>%{customdata[1]}<extra></extra>"),
        ))
        # Direct label at the head of the tail (flipped left near the right edge)
        hx, hy = df["ratio"].iloc[-1], df["momentum"].iloc[-1]
        near_right = hx > xr[1] - 0.2 * (xr[1] - xr[0])
        near_top = hy > yr[1] - 0.08 * (yr[1] - yr[0])
        pos = ("bottom" if near_top else "top") + (" left" if near_right else " right")
        fig.add_trace(go.Scatter(
            x=[hx], y=[hy], mode="text",
            text=[f"<b>{tk}</b>"], textposition=pos,
            textfont=dict(size=12, color=TEXT_PRIMARY), legendgroup=tk,
            showlegend=False, hoverinfo="skip",
        ))

    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=TEXT_PRIMARY)),
        height=height, plot_bgcolor="white", paper_bgcolor="white",
        margin=dict(l=60, r=20, t=60, b=50),
        font=dict(color=TEXT_SECONDARY),
        legend=dict(orientation="v", x=1.01, y=1, font=dict(size=11, color=TEXT_PRIMARY),
                    title=dict(text="Click to hide / double-click to isolate", font=dict(size=10))),
        hoverlabel=dict(bgcolor="white", font_color=TEXT_PRIMARY),
    )
    fig.update_xaxes(title="JdK RS-Ratio (approx.)", range=xr, gridcolor=GRID,
                     zeroline=False, showline=True, linecolor="#cccccc")
    fig.update_yaxes(title="JdK RS-Momentum (approx.)", range=yr, gridcolor=GRID,
                     zeroline=False, showline=True, linecolor="#cccccc")
    return fig


def _rs_cell(v):
    """Diverging blue (outperform) <-> red (underperform), gray-ish midpoint."""
    if pd.isna(v):
        return "color: #9c9c9c"
    a = min(abs(v) / 10.0, 1.0) * 0.55 + 0.05
    rgb = "37,125,224" if v > 0 else "236,70,71"
    return f"background-color: rgba({rgb},{a:.2f}); color: {TEXT_PRIMARY}"


def _quad_cell(q):
    if q in QUADRANT_FILL:
        return (f"background-color: {QUADRANT_FILL[q].replace('0.10', '0.22').replace('0.12', '0.25')};"
                f" color: {QUADRANT_TEXT[q]}; font-weight: 600")
    return ""


def style_rs_table(df: pd.DataFrame, period_cols):
    fmt = {c: "{:+.2f}%" for c in period_cols}
    fmt["RS Score"] = "{:+.2f}"
    styler = df.style.format(fmt, na_rep="—")
    styler = styler.map(_rs_cell, subset=list(period_cols) + ["RS Score"])
    quad_cols = [c for c in df.columns if c.startswith("RRG")]
    if quad_cols:
        styler = styler.map(_quad_cell, subset=quad_cols)
    return styler
