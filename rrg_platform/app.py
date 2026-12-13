"""Sector Rotation (RRG) platform.

Run with:  streamlit run app.py
"""

import os

import pandas as pd
import streamlit as st

from charts import rrg_figure, style_rs_table
from data import download_prices, synthetic_prices
from rrg import RS_PERIODS, TIMEFRAMES, quadrant, relative_strength_table, rrg_tails
from universe import BENCHMARK, INDUSTRIES, SECTORS, all_tickers, label

st.set_page_config(page_title="Sector Rotation · RRG", layout="wide")


@st.cache_data(ttl=3600, show_spinner="Downloading prices from Yahoo Finance…")
def load_live(tickers: tuple) -> pd.DataFrame:
    return download_prices(tickers, period="10y")


@st.cache_data
def load_demo(tickers: tuple) -> pd.DataFrame:
    return synthetic_prices(tickers)


# ---------------------------------------------------------------- sidebar
st.sidebar.header("Settings")
timeframe = st.sidebar.radio("Timeframe", list(TIMEFRAMES), horizontal=True)
cfg = TIMEFRAMES[timeframe]
tail = st.sidebar.slider(f"Tail length ({cfg['unit']})", 3, 52, cfg["tail"],
                         key=f"tail_{timeframe}",
                         help="Defaults: 20 days, 12 weeks, 12 months.")
industry_bench = st.sidebar.radio(
    "Industry benchmark", ["SPY", "Parent sector"],
    help="Industry RRGs and tables measure strength against SPY, or against "
         "their own sector ETF (e.g. SMH vs XLK).")
with st.sidebar.expander("Advanced"):
    window = st.number_input("Z-score window (bars)", 10, 100, cfg["window"],
                             key=f"win_{timeframe}")
    smooth = st.number_input("RS smoothing (EMA bars)", 1, 30, cfg["smooth"],
                             key=f"sm_{timeframe}")
    source = st.radio("Data source", ["Live (Yahoo Finance)", "Synthetic demo"],
                      index=1 if os.environ.get("RRG_DEMO") == "1" else 0,
                      help="Synthetic demo data is made up; use it only to try the app offline.")
if st.sidebar.button("Refresh data"):
    st.cache_data.clear()

# ---------------------------------------------------------------- data
tickers = tuple(all_tickers())
demo = source == "Synthetic demo"
try:
    prices = load_demo(tickers) if demo else load_live(tickers)
except Exception as exc:  # network / Yahoo errors
    st.error(f"Could not download prices: {exc}\n\n"
             "Check your internet connection, or pick *Synthetic demo* under "
             "Settings → Advanced to try the app offline.")
    st.stop()

if BENCHMARK not in prices:
    st.error("No data for the benchmark SPY.")
    st.stop()

missing = [t for t in tickers if t not in prices.columns]
spy = prices[BENCHMARK]
asof = prices.index[-1].strftime("%b %d, %Y")
demo_tag = " · SYNTHETIC DEMO DATA" if demo else ""

st.title("Sector Rotation — Relative Rotation Graphs")
st.caption(f"Benchmark: SPY · {timeframe} · tail {tail} {cfg['unit']} · data through {asof}{demo_tag}")
if demo:
    st.warning("Showing **synthetic demo data**, not market data. Switch the data "
               "source to *Live* under Settings → Advanced.")
if missing:
    st.info("No data for: " + ", ".join(missing))

with st.expander("How to read an RRG"):
    st.markdown(
        "- **RS-Ratio** (x-axis) measures the *trend* of relative strength vs. the "
        "benchmark; above 100 = outperforming.\n"
        "- **RS-Momentum** (y-axis) measures the *rate of change* of RS-Ratio; above "
        "100 = relative strength is improving.\n"
        "- Quadrants: **Leading** (top-right), **Weakening** (bottom-right), "
        "**Lagging** (bottom-left), **Improving** (top-left). Securities usually "
        "rotate **clockwise** through them.\n"
        "- Each tail shows the last N bars; the large marker is the latest bar.\n"
        "- RS-Ratio/RS-Momentum here are open approximations of the proprietary "
        "JdK indicators (rolling z-scores of smoothed relative strength and of its "
        "rate of change, centred on 100), so "
        "values differ slightly from commercial RRG tools."
    )


def rs_table(tks, bench_series, tails, names=label):
    present = [t for t in tks if t in prices.columns]
    tbl = relative_strength_table(prices[present], bench_series)
    tbl["RS Score"] = tbl[list(RS_PERIODS)].mean(axis=1)
    quad_col = f"RRG ({timeframe})"
    tbl[quad_col] = [quadrant(*tails[t].iloc[-1]) if t in tails else "n/a" for t in tbl.index]
    tbl.insert(0, "Name", [names(t) for t in tbl.index])
    tbl.index.name = "ETF"
    return tbl.sort_values("RS Score", ascending=False)


def table_height(n):
    return 38 + 35 * n


# ---------------------------------------------------------------- sectors
sector_tks = [t for t in SECTORS if t in prices.columns]
sector_tails = rrg_tails(prices[sector_tks], spy, timeframe, tail=tail,
                         window=window, smooth=smooth)
st.plotly_chart(
    rrg_figure(sector_tails, SECTORS,
               f"Sector ETFs vs SPY — {timeframe}, last {tail} {cfg['unit']}{demo_tag}",
               height=650),
    width="stretch")

st.subheader("Sector relative strength vs SPY")
st.caption("Relative performance = change in the ETF/SPY price ratio over each lookback "
           "(1M = 21, 3M = 63, 6M = 126, 9M = 189, 12M = 252 trading days). "
           "RS Score = average of the five. Click a column header to sort.")
sector_table = rs_table(sector_tks, spy, sector_tails)
st.dataframe(style_rs_table(sector_table, RS_PERIODS), width="stretch",
             height=table_height(len(sector_table)))

# ---------------------------------------------------------------- industries
st.subheader("Industry drill-down")
st.caption("Open a sector to see its industry ETFs. Sectors are ordered by RS Score."
           + (" Industries are measured against SPY; the parent sector is drawn as a "
              "gray dotted tail for reference." if industry_bench == "SPY" else
              " Industries are measured against their parent sector ETF."))

for sec in sector_table.index:
    inds = [t for t in INDUSTRIES.get(sec, {}) if t in prices.columns]
    row = sector_table.loc[sec]
    head = (f"**{sec}** · {SECTORS[sec]} — {row[f'RRG ({timeframe})']} · "
            f"3M {row['3M']:+.1f}% · 12M {row['12M']:+.1f}% vs SPY")
    with st.expander(head):
        if not inds:
            st.write("No industry ETF data available.")
            continue
        if industry_bench == "SPY":
            bench, bench_name, plot_tks, ref = spy, "SPY", inds + [sec], sec
        else:
            bench, bench_name, plot_tks, ref = prices[sec], sec, inds, None
        tails = rrg_tails(prices[plot_tks], bench, timeframe, tail=tail,
                          window=window, smooth=smooth)
        names = {**INDUSTRIES[sec], sec: SECTORS[sec]}
        st.plotly_chart(
            rrg_figure(tails, names,
                       f"{SECTORS[sec]} industries vs {bench_name} — {timeframe}, "
                       f"last {tail} {cfg['unit']}{demo_tag}",
                       reference=ref, height=560),
            width="stretch", key=f"rrg_{sec}")
        tbl = rs_table(plot_tks, bench, tails)
        st.markdown(f"**Relative strength vs {bench_name}**")
        st.dataframe(style_rs_table(tbl, RS_PERIODS), width="stretch",
                     height=table_height(len(tbl)), key=f"tbl_{sec}")
