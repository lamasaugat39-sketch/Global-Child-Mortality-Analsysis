#!/usr/bin/env python3
"""Download market, dividend, split, snapshot and financial data via yfinance."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

# Allow running as a script from src/ or the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (  # noqa: E402
    HISTORY_END,
    HISTORY_START,
    INFO_SNAPSHOT_FIELDS,
    TICKERS,
    YF_DIR,
)
from utils import append_log, ensure_dirs, now_ist_str, with_retry, write_json  # noqa: E402

SOURCE_URL = "https://pypi.org/project/yfinance/"
YAHOO_QUOTE_BASE = "https://finance.yahoo.com/quote/{ticker}"


def _history(ticker: yf.Ticker) -> pd.DataFrame:
    # period="max" keeps the longest Yahoo history; later inventory reports the actual range.
    df = ticker.history(period="max", auto_adjust=False, actions=True, timeout=60)
    if df is None or df.empty:
        raise RuntimeError(f"Empty history for {ticker.ticker}")
    df = df.reset_index()
    # Normalise the date column name and drop timezone for a clean CSV.
    date_col = "Date" if "Date" in df.columns else df.columns[0]
    df = df.rename(columns={date_col: "date"})
    df["date"] = pd.to_datetime(df["date"], utc=True).dt.tz_convert("America/Toronto").dt.date
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def _safe_frame(getter, label: str) -> pd.DataFrame:
    try:
        obj = getter()
    except Exception as exc:  # noqa: BLE001
        append_log(f"{label}: {type(exc).__name__}: {exc}", "WARN")
        return pd.DataFrame()
    if obj is None:
        return pd.DataFrame()
    if isinstance(obj, pd.Series):
        if obj.empty:
            return pd.DataFrame()
        frame = obj.to_frame(name="value").reset_index()
        frame = frame.rename(columns={frame.columns[0]: "date"})
        return frame
    if isinstance(obj, pd.DataFrame):
        return obj
    return pd.DataFrame()


def _statement_to_long(df: pd.DataFrame, ticker: str, statement: str, freq: str) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    # yfinance statements: line items in the index, period-end dates in columns.
    long = df.copy()
    long.index.name = "line_item"
    long = long.reset_index().melt(id_vars="line_item", var_name="period_end", value_name="value")
    long.insert(0, "ticker", ticker)
    long.insert(1, "statement", statement)
    long.insert(2, "frequency", freq)
    long["retrieved_at_ist"] = now_ist_str()
    return long


def collect_one(symbol: str, meta: dict) -> dict:
    out_dir = YF_DIR / symbol.replace("^", "INDEX_")
    ensure_dirs(out_dir)
    append_log(f"yfinance: starting {symbol} ({meta['name']})")

    ticker = yf.Ticker(symbol)

    history = with_retry(lambda: _history(ticker), retries=5, base_delay=3.0, label=f"{symbol} history")
    history.insert(0, "ticker", symbol)
    history["retrieved_at_ist"] = now_ist_str()
    history_path = out_dir / "ohlcv_daily.csv"
    history.to_csv(history_path, index=False)

    # Dedicated dividend and split series (may be empty for the index).
    dividends = _safe_frame(lambda: ticker.dividends, f"{symbol} dividends")
    if not dividends.empty:
        dividends.insert(0, "ticker", symbol)
        dividends["retrieved_at_ist"] = now_ist_str()
        dividends.to_csv(out_dir / "dividends.csv", index=False)
    else:
        # Still write an empty file with a header so the layout is predictable.
        pd.DataFrame(columns=["ticker", "date", "value", "retrieved_at_ist"]).to_csv(
            out_dir / "dividends.csv", index=False
        )

    splits = _safe_frame(lambda: ticker.splits, f"{symbol} splits")
    if not splits.empty:
        splits.insert(0, "ticker", symbol)
        splits["retrieved_at_ist"] = now_ist_str()
        splits.to_csv(out_dir / "splits.csv", index=False)
    else:
        pd.DataFrame(columns=["ticker", "date", "value", "retrieved_at_ist"]).to_csv(
            out_dir / "splits.csv", index=False
        )

    info = with_retry(lambda: ticker.info or {}, retries=4, base_delay=2.0, label=f"{symbol} info")
    write_json(out_dir / "info.json", info)

    # Annual and quarterly statements.
    statements = {
        ("income", "annual"): lambda: ticker.income_stmt,
        ("income", "quarterly"): lambda: ticker.quarterly_income_stmt,
        ("balance_sheet", "annual"): lambda: ticker.balance_sheet,
        ("balance_sheet", "quarterly"): lambda: ticker.quarterly_balance_sheet,
        ("cashflow", "annual"): lambda: ticker.cashflow,
        ("cashflow", "quarterly"): lambda: ticker.quarterly_cashflow,
    }
    long_frames = []
    for (statement, freq), getter in statements.items():
        frame = _safe_frame(getter, f"{symbol} {freq} {statement}")
        if not frame.empty:
            frame.to_csv(out_dir / f"{statement}_{freq}_wide.csv")
            long_frames.append(_statement_to_long(frame, symbol, statement, freq))
    if long_frames:
        pd.concat(long_frames, ignore_index=True).to_csv(out_dir / "financials_long.csv", index=False)
    else:
        pd.DataFrame(
            columns=["ticker", "statement", "frequency", "line_item", "period_end", "value", "retrieved_at_ist"]
        ).to_csv(out_dir / "financials_long.csv", index=False)

    date_min = str(history["date"].min())
    date_max = str(history["date"].max())
    n_rows = int(len(history))
    n_div = int((history.get("dividends", pd.Series(dtype=float)).fillna(0) != 0).sum()) if "dividends" in history else 0
    append_log(
        f"yfinance: {symbol} saved {n_rows} daily rows {date_min} to {date_max}; "
        f"non-zero dividend days={n_div}; info fields={len(info)}"
    )
    return {
        "ticker": symbol,
        "name": meta["name"],
        "role": meta["role"],
        "rows": n_rows,
        "date_min": date_min,
        "date_max": date_max,
        "history_covers_from_2015": date_min <= HISTORY_START,
        "info_keys": len(info),
        "retrieved_at_ist": now_ist_str(),
        "source": SOURCE_URL,
        "yahoo_url": YAHOO_QUOTE_BASE.format(ticker=symbol),
    }


def build_snapshots(summaries: list[dict]) -> None:
    rows = []
    for summary in summaries:
        symbol = summary["ticker"]
        path = YF_DIR / symbol.replace("^", "INDEX_") / "info.json"
        if not path.exists():
            continue
        info = json.loads(path.read_text(encoding="utf-8"))
        row = {"ticker": symbol, "name": summary["name"], "role": summary["role"]}
        for field in INFO_SNAPSHOT_FIELDS:
            row[field] = info.get(field)
        row["retrieved_at_ist"] = now_ist_str()
        # Note: in yfinance 1.8, dividendYield for SRU-UN.TO arrived already scaled
        # as a percent (e.g. 6.57) while trailingAnnualDividendYield was a fraction
        # (e.g. 0.0657). Keep the raw values and document this in SOURCES.md.
        rows.append(row)
    snap = pd.DataFrame(rows)
    snap.to_csv(YF_DIR / "info_snapshot.csv", index=False)
    write_json(YF_DIR / "info_snapshot.json", rows)


def combine_series() -> None:
    prices = []
    dividends = []
    splits = []
    financials = []
    for symbol in TICKERS:
        folder = YF_DIR / symbol.replace("^", "INDEX_")
        p = folder / "ohlcv_daily.csv"
        if p.exists():
            prices.append(pd.read_csv(p))
        d = folder / "dividends.csv"
        if d.exists():
            df = pd.read_csv(d)
            if not df.empty:
                dividends.append(df)
        s = folder / "splits.csv"
        if s.exists():
            df = pd.read_csv(s)
            if not df.empty:
                splits.append(df)
        f = folder / "financials_long.csv"
        if f.exists():
            df = pd.read_csv(f)
            if not df.empty:
                financials.append(df)

    if prices:
        all_px = pd.concat(prices, ignore_index=True)
        all_px.to_csv(YF_DIR / "all_ohlcv_daily.csv", index=False)
        # Convenience slice used later in the pipeline (assignment minimum window).
        all_px["date"] = pd.to_datetime(all_px["date"])
        sliced = all_px[all_px["date"] >= pd.Timestamp(HISTORY_START)]
        sliced.to_csv(YF_DIR / "all_ohlcv_daily_from_2015.csv", index=False)
    if dividends:
        pd.concat(dividends, ignore_index=True).to_csv(YF_DIR / "all_dividends.csv", index=False)
    else:
        pd.DataFrame(columns=["ticker", "date", "value"]).to_csv(YF_DIR / "all_dividends.csv", index=False)
    if splits:
        pd.concat(splits, ignore_index=True).to_csv(YF_DIR / "all_splits.csv", index=False)
    else:
        pd.DataFrame(columns=["ticker", "date", "value"]).to_csv(YF_DIR / "all_splits.csv", index=False)
    if financials:
        pd.concat(financials, ignore_index=True).to_csv(YF_DIR / "all_financials_long.csv", index=False)
    else:
        pd.DataFrame(columns=["ticker", "statement", "frequency", "line_item", "period_end", "value"]).to_csv(
            YF_DIR / "all_financials_long.csv", index=False
        )


def main() -> int:
    ensure_dirs(YF_DIR)
    append_log(f"yfinance collection started (yfinance {yf.__version__}); window at least {HISTORY_START} to {HISTORY_END}")
    summaries = []
    failures = []
    for i, (symbol, meta) in enumerate(TICKERS.items()):
        try:
            summaries.append(collect_one(symbol, meta))
        except Exception as exc:  # noqa: BLE001
            append_log(f"yfinance: FAILED {symbol}: {type(exc).__name__}: {exc}", "ERROR")
            failures.append({"ticker": symbol, "error": f"{type(exc).__name__}: {exc}"})
        if i < len(TICKERS) - 1:
            time.sleep(2.5)
    write_json(YF_DIR / "collection_summary.json", {"retrieved_at_ist": now_ist_str(), "ok": summaries, "failures": failures})
    if summaries:
        build_snapshots(summaries)
        combine_series()
        pd.DataFrame(TICKERS).T.reset_index(names="yahoo_ticker").to_csv(YF_DIR / "tickers.csv", index=False)
    append_log(f"yfinance collection finished: {len(summaries)} ok, {len(failures)} failed")
    return 1 if failures and not summaries else 0


if __name__ == "__main__":
    raise SystemExit(main())
