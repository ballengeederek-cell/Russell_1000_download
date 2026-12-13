"""Relative Rotation Graph (RRG) and relative-strength calculations.

The exact JdK RS-Ratio / RS-Momentum formulas are proprietary. This module uses
the widely used open approximation:

    RS          = price / benchmark, smoothed with an EMA
    RS-Ratio    = 100 + (RS / its moving average - 1), scaled by its own
                  long-run standard deviation          -> trend of relative strength
    RS-Momentum = 100 + rate of change of RS-Ratio (EMA-smoothed), scaled by
                  its long-run standard deviation       -> speed of that trend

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
#   tail   - points shown on the chart
#   window - moving average the RS trend is measured against
#   smooth - EMA span applied to raw RS
#   lag    - bars over which RS-Ratio's rate of change is taken
#   msmooth- EMA span applied to that rate of change
#   norm   - lookback of the standard deviation used for scaling
TIMEFRAMES = {
    "Daily": {"rule": None, "tail": 20, "window": 20, "smooth": 10, "lag": 5,
              "msmooth": 5, "norm": 100, "unit": "days"},
    "Weekly": {"rule": "W-FRI", "tail": 12, "window": 14, "smooth": 4, "lag": 2,
               "msmooth": 3, "norm": 52, "unit": "weeks"},
    "Monthly": {"rule": "ME", "tail": 12, "window": 12, "smooth": 4, "lag": 2,
                "msmooth": 2, "norm": 36, "unit": "months"},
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


def _scaled(s: pd.DataFrame, norm: int) -> pd.DataFrame:
    std = s.rolling(norm, min_periods=max(norm // 2, 5)).std()
    return s / std.replace(0, np.nan)


def rrg_components(prices: pd.DataFrame, benchmark: pd.Series, window: int = 14,
                   smooth: int = 3, lag: int = 1, msmooth: int = 1, norm: int = 52):
    """Return (rs_ratio, rs_momentum) DataFrames, one column per ticker."""
    rs = prices.div(benchmark, axis=0)
    if smooth > 1:
        rs = rs.ewm(span=smooth, adjust=False).mean()
    dev = rs / rs.rolling(window).mean() - 1
    rs_ratio = 100 + _scaled(dev, norm)
    roc = rs_ratio.diff(lag)
    if msmooth > 1:
        roc = roc.ewm(span=msmooth, adjust=False).mean()
    rs_momentum = 100 + _scaled(roc, norm)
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
                                lag=cfg["lag"], msmooth=cfg["msmooth"], norm=cfg["norm"])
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
