"""Cross-check and back-test the SQL forecast baseline.

Run after `python sql/run_all.py` (reads data/output/finance.db):

    python python/forecast_baseline.py [--holdout 6]

1. Reconciles the SQL linear trend (05_forecast_baseline.sql) with numpy.polyfit - fails loudly
   if they disagree, so the SQL maths is tested, not trusted.
2. Back-tests four transparent methods on a hold-out window (last N months):
   naive (last value), MA3 flat, linear trend, linear trend x seasonal index.
3. Writes data/output/forecast_backtest.csv.

Every number printed on the synthetic sample is a SAMPLE result: it shows the method works, not
how accurate the forecast would be on the real AdventureWorks data.
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "output" / "finance.db"


def seasonal_index(train: pd.DataFrame, fitted: np.ndarray) -> pd.Series:
    ratio = train["y"].to_numpy() / fitted
    idx = pd.Series(ratio, index=train["month"]).groupby(level=0).mean()
    return idx / idx.mean()


def forecast(train: pd.DataFrame, horizon: int) -> pd.DataFrame:
    t = np.arange(1, len(train) + 1)
    slope, intercept = np.polyfit(t, train["y"].to_numpy(), 1)
    fitted = intercept + slope * t
    s_idx = seasonal_index(train, fitted)
    future_t = np.arange(len(train) + 1, len(train) + horizon + 1)
    last = train["month_start"].iloc[-1]
    months = pd.date_range(last + pd.offsets.MonthBegin(1), periods=horizon, freq="MS")
    trend = intercept + slope * future_t
    return pd.DataFrame({
        "month_start": months,
        "naive": train["y"].iloc[-1],
        "ma3_flat": train["y"].iloc[-3:].mean(),
        "linear_trend": trend,
        "trend_seasonal": trend * np.array([s_idx.get(m.month, 1.0) for m in months]),
    })


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--holdout", type=int, default=6)
    args = ap.parse_args()
    if not DB.exists():
        print("run `python sql/run_all.py` first")
        return 1

    con = sqlite3.connect(DB)
    series = pd.read_sql("SELECT month_start, month, net_revenue AS y FROM vw_pnl_monthly ORDER BY month_start",
                         con, parse_dates=["month_start"])
    sql_fit = pd.read_sql("SELECT slope_per_month, intercept FROM vw_forecast_series LIMIT 1", con).iloc[0]
    sql_fc = pd.read_sql("SELECT month_start, forecast_linear_trend FROM vw_revenue_forecast", con,
                         parse_dates=["month_start"])
    con.close()

    # 1. Reconcile SQL vs numpy on the full series
    t = np.arange(1, len(series) + 1)
    slope, intercept = np.polyfit(t, series["y"].to_numpy(), 1)
    py_fc = intercept + slope * np.arange(len(series) + 1, len(series) + len(sql_fc) + 1)
    max_diff = float(np.max(np.abs(py_fc - sql_fc["forecast_linear_trend"].to_numpy())))
    print(f"months of actuals: {len(series)}  ({series['month_start'].min():%Y-%m} to {series['month_start'].max():%Y-%m})")
    print(f"slope/month   SQL {sql_fit['slope_per_month']:.4f}   numpy {slope:.4f}")
    print(f"intercept     SQL {sql_fit['intercept']:.4f}   numpy {intercept:.4f}")
    print(f"max |SQL - numpy| forecast difference: {max_diff:.4f}")
    if max_diff > 0.05:     # SQL rounds forecast to cents
        print("MISMATCH between SQL and numpy linear trend")
        return 1

    # 2. Back-test on the hold-out window
    train, test = series.iloc[:-args.holdout], series.iloc[-args.holdout:]
    fc = forecast(train, args.holdout)
    actual = test["y"].to_numpy()
    rows = []
    for m in ["naive", "ma3_flat", "linear_trend", "trend_seasonal"]:
        err = fc[m].to_numpy() - actual
        rows.append({"method": m,
                     "mae": round(float(np.mean(np.abs(err))), 2),
                     "mape_pct": round(float(np.mean(np.abs(err) / actual) * 100), 2),
                     "bias_pct": round(float(np.sum(err) / np.sum(actual) * 100), 2)})
    result = pd.DataFrame(rows).sort_values("mape_pct")
    print(f"\nback-test: train {len(train)} months, hold-out {len(test)} months "
          f"({test['month_start'].min():%Y-%m} to {test['month_start'].max():%Y-%m}) - SYNTHETIC SAMPLE")
    print(result.to_string(index=False))
    best = result.iloc[0]["method"]
    print(f"\nlowest hold-out MAPE on this sample: {best}")

    out = ROOT / "data" / "output" / "forecast_backtest.csv"
    result.to_csv(out, index=False)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
