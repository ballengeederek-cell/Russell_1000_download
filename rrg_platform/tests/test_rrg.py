import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data import synthetic_prices  # noqa: E402
from rrg import TIMEFRAMES, quadrant, relative_strength_table, rrg_tails, resample  # noqa: E402


def _prices():
    return synthetic_prices(["SPY", "XLK", "XLV", "XLE"])


def test_tail_lengths_match_timeframe():
    p = _prices()
    for tf, cfg in TIMEFRAMES.items():
        tails = rrg_tails(p.drop(columns="SPY"), p["SPY"], tf)
        assert set(tails) == {"XLK", "XLV", "XLE"}
        for df in tails.values():
            assert len(df) == cfg["tail"], tf
            assert df.notna().all().all()


def test_quadrants():
    assert quadrant(101, 101) == "Leading"
    assert quadrant(101, 99) == "Weakening"
    assert quadrant(99, 99) == "Lagging"
    assert quadrant(99, 101) == "Improving"


def test_outperformer_has_ratio_above_100():
    idx = pd.bdate_range("2022-01-01", periods=300)
    spy = pd.Series(np.linspace(100, 110, 300), index=idx)
    strong = pd.DataFrame({"UP": spy * np.linspace(1, 1.5, 300)}, index=idx)
    tails = rrg_tails(strong, spy, "Daily")
    assert (tails["UP"]["ratio"] > 100).all()


def test_relative_strength_values():
    idx = pd.bdate_range("2022-01-01", periods=300)
    spy = pd.Series(100.0, index=idx)
    etf = pd.DataFrame({"A": 100.0}, index=idx)
    etf.iloc[-21:, 0] = 110.0  # +10% over the last month, SPY flat
    rs = relative_strength_table(etf, spy)
    assert abs(rs.loc["A", "1M"] - 10) < 1e-9
    assert abs(rs.loc["A", "12M"] - 10) < 1e-9


def test_weekly_bars_use_last_trading_day():
    p = _prices()
    w = resample(p, "Weekly")
    assert w.index[-1] == p.index[-1]
