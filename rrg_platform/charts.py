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


def _place_labels(heads, xr, yr, height, plot_w=780.0, char_w=7.6, label_h=16.0):
    """Choose a label position for each tail head that avoids other labels and markers.

    Works in approximate pixels (the chart is responsive, so plot_w is a typical
    width). Tries offsets around the head, nearest first; returns, per head,
    (x, y, needs_leader_line) in data coordinates.
    """
    plot_h = height - 110.0
    sx = plot_w / (xr[1] - xr[0])
    sy = plot_h / (yr[1] - yr[0])

    def px(x, y):
        return (x - xr[0]) * sx, (yr[1] - y) * sy

    head_px = [px(h[2]["ratio"].iloc[-1], h[2]["momentum"].iloc[-1]) for h in heads]
    tail_px = [px(x, y) for h in heads for x, y in zip(h[2]["ratio"], h[2]["momentum"])]

    def overlap(a, b):  # boxes as (x0, y0, x1, y1)
        w = min(a[2], b[2]) - max(a[0], b[0])
        h = min(a[3], b[3]) - max(a[1], b[1])
        return w * h if w > 0 and h > 0 else 0.0

    # Crowded heads first, so they get the best spots
    def crowd(i):
        hx, hy = head_px[i]
        return -sum(1 for j, (x, y) in enumerate(head_px) if j != i and abs(x - hx) < 70 and abs(y - hy) < 30)
    order = sorted(range(len(heads)), key=crowd)

    placed, result = [], [None] * len(heads)
    for i in order:
        text = heads[i][1]
        w = char_w * len(text) + 6
        hx, hy = head_px[i]
        base = [(w / 2 + 9, -12), (-(w / 2 + 9), -12), (w / 2 + 9, 12), (-(w / 2 + 9), 12),
                (w / 2 + 11, 0), (-(w / 2 + 11), 0), (0, -19), (0, 19)]
        best = None
        for scale in (1.0, 1.7, 2.4, 3.2):
            for dx, dy in base:
                cx, cy = hx + dx * scale, hy + dy * scale
                box = (cx - w / 2, cy - label_h / 2, cx + w / 2, cy + label_h / 2)
                cost = sum(overlap(box, p) for p in placed) * 20
                cost += sum(overlap(box, (x - 9, y - 9, x + 9, y + 9)) for x, y in head_px) * 20
                cost += sum(1 for x, y in tail_px if box[0] <= x <= box[2] and box[1] <= y <= box[3]) * 15
                if box[0] < 0 or box[2] > plot_w or box[1] < 0 or box[3] > plot_h:
                    cost += 5000
                cost += (scale - 1) * 40  # prefer staying close
                if best is None or cost < best[0]:
                    best = (cost, cx, cy, box, scale > 1.0)
            if best[0] < 1:  # a clean spot at this distance
                break
        _, cx, cy, box, leader = best
        placed.append(box)
        result[i] = (xr[0] + cx / sx, yr[1] - cy / sy, leader)
    return result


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
    heads = []
    for tk, df in tails.items():
        is_ref = tk == reference
        if is_ref:
            style = {"color": REFERENCE_COLOR, "dash": "dot", "symbol": "square"}
            label = f"{tk} (sector)"
            label_text = tk
        else:
            style = series_style(i)
            i += 1
            label = label_text = tk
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
        heads.append((tk, label_text, df, style["color"]))

    # Direct labels at the head of each tail, placed so they don't collide
    for (tk, text, df, color), (lx, ly, leader) in zip(heads, _place_labels(heads, xr, yr, height)):
        hx, hy = df["ratio"].iloc[-1], df["momentum"].iloc[-1]
        if leader:
            fig.add_trace(go.Scatter(
                x=[hx, lx], y=[hy, ly], mode="lines", line=dict(color=color, width=1.5),
                legendgroup=tk, showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(
            x=[lx], y=[ly], mode="text", text=[f"<b>{text}</b>"], textposition="middle center",
            textfont=dict(size=12, color=TEXT_PRIMARY), legendgroup=tk,
            showlegend=False, hoverinfo="skip"))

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
