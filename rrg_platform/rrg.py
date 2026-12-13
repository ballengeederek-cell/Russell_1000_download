"""Relative Rotation Graph (RRG) and relative-strength calculations.

The exact JdK RS-Ratio / RS-Momentum formulas are proprietary. This module uses
the common open replication (rolling z-scores centred on 100):

    RS          = 100 * price / benchmark, smoothed with an EMA
    RS-Ratio    = 100 + (RS - rolling mean(RS)) / rolling std(RS)
    RS-Momentum = 100 + (ROC - rolling mean(ROC)) / rolling std(ROC),
                  where ROC = % rate of change of RS-Ratio over `lag` bars

Both indicators are centred on 100, so the four quadrants are:
    Leading   (ratio >= 100, momentum >= 100)
    Weakening (ratio >= 100, momentum <  100)
    Lagging   (ratio <  100, momentum <  100)
    Improving (ratio <  100, momentum >= 100)
and a security normally rotates through them clockwise.
"""

import numpy as np
import pandas as pd

# Settings per timeframe (all in bars of that timeframe):
#   tail    - points shown on the chart
#   smooth  - EMA span applied to raw RS
#   window  - rolling z-score window for RS-Ratio
#   lag     - bars over which RS-Ratio's rate of change is taken
#   mwindow - rolling z-score window for RS-Momentum
# Daily follows the common 50-period replication; weekly and monthly use shorter
# windows that fit the available history and rotated most cleanly on real data.
TIMEFRAMES = {
    "Daily": {"rule": None, "tail": 20, "smooth": 14, "window": 50, "lag": 5,
              "mwindow": 50, "unit": "days"},
    "Weekly": {"rule": "W-FRI", "tail": 12, "smooth": 14, "window": 26, "lag": 2,
               "mwindow": 26, "unit": "weeks"},
    "Monthly": {"rule": "ME", "tail": 12, "smooth": 10, "window": 24, "lag": 2,
                "mwindow": 24, "unit": "months"},
}

# Lookbacks for the relative-strength tables, in trading days
RS_PERIODS = {"1M": 21, "3M": 63, "6M": 126, "9M": 189, "12M": 252}

QUADRANT_COLORS = {
    "Leading": "#2e9e44",
    "Weakening": "#c99a06",
    "Lagging": "#d0403a",
    "Improving": "#3a78c9",
}


def resample(prices: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Daily closes -> closes on the timeframe's bars (last close of each bar).

    The current, still-open week or month is kept as the latest bar, as RRG
    tools do.
    """
    rule = TIMEFRAMES[timeframe]["rule"]
    if rule is None:
        return prices
    out = prices.resample(rule).last()
    # Label each bar with the actual last trading date in it, not the period end
    last_dates = prices.index.to_series().resample(rule).last()
    out.index = pd.DatetimeIndex(last_dates.values)
    return out.dropna(how="all")


def _zscore(s: pd.DataFrame, n: int) -> pd.DataFrame:
    roll = s.rolling(n, min_periods=n)
    return (s - roll.mean()) / roll.std().replace(0, np.nan)


def rrg_components(prices: pd.DataFrame, benchmark: pd.Series, window: int = 50,
                   smooth: int = 14, lag: int = 1, mwindow: int | None = None):
    """Return (rs_ratio, rs_momentum) DataFrames, one column per ticker."""
    rs = prices.div(benchmark, axis=0) * 100
    if smooth > 1:
        rs = rs.ewm(span=smooth, adjust=False).mean()
    rs_ratio = 100 + _zscore(rs, window)
    roc = (rs_ratio / rs_ratio.shift(lag) - 1) * 100
    rs_momentum = 100 + _zscore(roc, mwindow or window)
    return rs_ratio, rs_momentum


def quadrant(ratio: float, momentum: float) -> str:
    if np.isnan(ratio) or np.isnan(momentum):
        return "n/a"
    if ratio >= 100:
        return "Leading" if momentum >= 100 else "Weakening"
    return "Improving" if momentum >= 100 else "Lagging"


def rrg_tails(prices: pd.DataFrame, benchmark: pd.Series, timeframe: str,
              tail: int | None = None, window: int | None = None,
              smooth: int | None = None) -> dict:
    """Compute the RRG tail (last `tail` points) for every column of `prices`.

    `prices` and `benchmark` are daily closes. Returns
    {ticker: DataFrame[date, ratio, momentum]} for tickers with enough data.
    """
    cfg = TIMEFRAMES[timeframe]
    tail = tail or cfg["tail"]
    window = window or cfg["window"]
    smooth = smooth or cfg["smooth"]
    joined = resample(prices.join(benchmark.rename("__bench__"), how="inner"), timeframe)
    bench = joined.pop("__bench__")
    ratio, mom = rrg_components(joined, bench, window=window, smooth=smooth,
                                lag=cfg["lag"], mwindow=window)
    tails = {}
    for t in joined.columns:
        df = pd.DataFrame({"ratio": ratio[t], "momentum": mom[t]}).dropna()
        if len(df) == 0:
            continue
        df = df.iloc[-tail:]
        df.index.name = "date"
        tails[t] = df
    return tails


def relative_strength_table(prices: pd.DataFrame, benchmark: pd.Series,
                            periods: dict = RS_PERIODS) -> pd.DataFrame:
    """Relative performance vs. the benchmark over each lookback, in percent.

    RS = (1 + ETF return) / (1 + benchmark return) - 1, i.e. the change in the
    ETF/benchmark price ratio. Positive = outperformed the benchmark.
    """
    joined = prices.join(benchmark.rename("__bench__"), how="inner").ffill()
    bench = joined.pop("__bench__")
    rows = {}
    for t in joined.columns:
        s = joined[t]
        valid = s.notna() & bench.notna()
        s, b = s[valid], bench[valid]
        row = {}
        for name, n in periods.items():
            if len(s) > n:
                etf_ret = s.iloc[-1] / s.iloc[-1 - n]
                bm_ret = b.iloc[-1] / b.iloc[-1 - n]
                row[name] = (etf_ret / bm_ret - 1) * 100
            else:
                row[name] = np.nan
        rows[t] = row
    return pd.DataFrame.from_dict(rows, orient="index", columns=list(periods))
