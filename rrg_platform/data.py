"""Price data loading: live from Yahoo Finance, or synthetic demo data."""

import numpy as np
import pandas as pd


def download_prices(tickers, period: str = "10y") -> pd.DataFrame:
    """Daily split/dividend-adjusted closes from Yahoo Finance.

    Returns a DataFrame indexed by date with one column per ticker. Tickers
    with no data are dropped.
    """
    import yfinance as yf

    raw = yf.download(list(tickers), period=period, interval="1d",
                      auto_adjust=True, progress=False, threads=True,
                      group_by="column")
    if raw is None or raw.empty:
        raise RuntimeError("Yahoo Finance returned no data.")
    if isinstance(raw.columns, pd.MultiIndex):
        closes = raw["Close"]
    else:  # a single ticker
        closes = raw[["Close"]].rename(columns={"Close": list(tickers)[0]})
    closes = closes.dropna(axis=1, how="all").sort_index()
    closes.index = pd.DatetimeIndex(closes.index).tz_localize(None)
    return closes


def synthetic_prices(tickers, years: int = 10, seed: int = 7) -> pd.DataFrame:
    """Made-up prices for trying the app offline. NOT market data.

    Each ticker gets a random walk plus a slow cycle relative to the
    benchmark, so the RRG tails rotate the way real ones do.
    """
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=252 * years)
    n = len(dates)
    t = np.arange(n)
    market = np.cumsum(rng.normal(0.0004, 0.011, n))
    out = {}
    for i, tk in enumerate(sorted(tickers)):
        if tk == "SPY":
            out[tk] = 400 * np.exp(market)
            continue
        period = rng.uniform(60, 400)          # cycle length in trading days
        phase = rng.uniform(0, 2 * np.pi)
        amp = rng.uniform(0.03, 0.12)
        cycle = amp * np.sin(2 * np.pi * t / period + phase)
        drift = np.cumsum(rng.normal(rng.normal(0, 0.0002), 0.006, n))
        out[tk] = rng.uniform(20, 200) * np.exp(market + cycle + drift)
    return pd.DataFrame(out, index=dates)
