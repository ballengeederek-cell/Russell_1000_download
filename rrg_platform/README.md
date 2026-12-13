# Sector Rotation Platform (RRG)

An interactive dashboard of **Relative Rotation Graphs** and **relative-strength
tables** for the 11 SPDR sector ETFs and their industry ETFs, benchmarked to SPY.

## What it shows

- **Sector RRG**: XLK, XLV, XLF, XLY, XLC, XLI, XLP, XLE, XLB, XLU and XLRE vs SPY.
  - Daily: last 20 days · Weekly: last 12 weeks · Monthly: last 12 months
    (tail length can be changed in the sidebar)
- **Sector relative-strength table**: 1, 3, 6, 9 and 12-month relative performance
  vs SPY, an RS Score (average of the five), and the current RRG quadrant.
- **Industry drill-down**: one drop-down per sector (ordered by RS Score) with an
  RRG and the same RS table for that sector's industry ETFs. Measure them against
  SPY (the parent sector is drawn as a gray dotted reference tail) or against the
  parent sector ETF itself.

## Run it

```bash
cd rrg_platform
pip install -r requirements.txt
streamlit run app.py
```

The browser opens at http://localhost:8501. Prices come from Yahoo Finance
(10 years of daily adjusted closes, cached for an hour; **Refresh data** reloads).
To try it offline, choose *Synthetic demo* under Settings → Advanced (or start it
with `RRG_DEMO=1`); that data is made up and labelled as such.

## How the numbers are calculated (`rrg.py`)

The JdK RS-Ratio and RS-Momentum formulas are proprietary, so this uses an open
approximation. Values are close in spirit but will not match commercial RRG
tools exactly.

| Step | Formula |
|---|---|
| Relative strength | `RS = 100 * ETF / benchmark`, EMA-smoothed |
| RS-Ratio (x-axis) | `100 + (RS - rolling mean(RS)) / rolling std(RS)` (rolling z-score) |
| RS-Momentum (y-axis) | `100 + z-score of the % rate of change of RS-Ratio over lag bars` |

Settings (`TIMEFRAMES` in `rrg.py`, EMA / z-score window / ROC lag): daily
14 / 50 / 5, weekly 14 / 26 / 2, monthly 10 / 24 / 2. Daily follows the common
50-period open replication; the weekly and monthly windows are shorter to fit the
available history and gave the cleanest clockwise rotation on real data. Weekly
bars close on the last trading day of the week, monthly bars on the last trading
day of the month; the current unfinished week/month is shown as the latest point.

Ticker labels are placed by a small collision-avoiding layout (`_place_labels`
in `charts.py`); a label pushed away from a crowded cluster gets a thin leader
line in its series color.

Relative-strength table: `(1 + ETF return) / (1 + SPY return) - 1` over 21, 63,
126, 189 and 252 trading days, i.e. the change in the ETF/SPY ratio.

## Customize

Edit `universe.py` to add or remove sector or industry ETFs. Tickers Yahoo can't
return are skipped and listed at the top of the page.

## Tests

```bash
cd rrg_platform && python -m pytest -q tests
```

## Web app with Robinhood data

`web/index.html` is a standalone version of the platform that runs as a
claude.ai artifact. Its **Pull fresh data from Robinhood** button fetches
dividend-adjusted daily (about 2.5 years) and monthly (10 years) closes through
the viewer's Robinhood connector (`get_equity_historicals` only) and caches them
in the browser. It makes no TradingView calls.

Instead of an RRG, the web app draws relative-strength line charts: each ETF's
price divided by the benchmark's, rebased to 0% at the start of the chosen
lookback (daily, weekly or monthly points), around a horizontal zero line. The
1-12 month RS tables match the Python app.

In each sector's industry table, tapping an industry ETF's ticker opens its
major holdings. The page asks Robinhood (`get_equity_fundamentals`) for each
stock's 30-day average volume, keeps those averaging over $100M a day in dollar
volume, then charts and tables their relative strength vs SPY or the ETF. The
holdings lists themselves (`HOLDINGS` in `web/index.html`) are typed in as of
mid-2026, US-listed names only, and are not refreshed automatically.

Tapping a stock in a holdings table, or a sector ETF in the sector table, opens
a year of daily candlesticks with volume, loaded from Robinhood
(`get_equity_historicals`, split-adjusted), with 10- and 21-day EMAs and 50- and
200-day SMAs computed from about 21 months of history.
