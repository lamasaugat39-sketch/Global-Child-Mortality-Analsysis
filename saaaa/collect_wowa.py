#!/usr/bin/env python3
"""Collect the Canadian REIT sector table from wowa.ca (web data collection) and keep a raw HTML snapshot."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import WOWA_DIR, WOWA_URL  # noqa: E402
from utils import append_log, ensure_dirs, http_get, now_ist_str, request_session, write_json  # noqa: E402


def clean_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [
        str(c).replace("\n", " ").strip() if not isinstance(c, tuple)
        else " ".join(str(x) for x in c if str(x) != "nan").strip()
        for c in df.columns
    ]
    return df


def main() -> int:
    ensure_dirs(WOWA_DIR)
    append_log(f"WOWA web data collection started: {WOWA_URL}")
    session = request_session()
    resp = http_get(WOWA_URL, session=session, timeout=90)
    html_path = WOWA_DIR / "reit-canada.html"
    html_path.write_bytes(resp.content)
    append_log(f"Saved raw HTML ({len(resp.content)} bytes, HTTP {resp.status_code})")

    soup = BeautifulSoup(resp.text, "lxml")
    title = soup.title.get_text(strip=True) if soup.title else ""
    # Capture any "last updated" / "as of" wording so staleness is documented.
    text = soup.get_text(" ", strip=True)
    staleness_notes = []
    for needle in ["Last Updated", "last updated", "as of", "As of", "August"]:
        idx = text.lower().find(needle.lower())
        if idx != -1:
            staleness_notes.append(text[max(0, idx - 40) : idx + 160])

    from io import StringIO

    tables = []
    raw_tables = []
    try:
        # Wrap in StringIO: passing a raw HTML string to flavor="lxml" is treated as a file path.
        raw_tables = pd.read_html(StringIO(resp.text), flavor="lxml")
    except Exception as exc:  # noqa: BLE001
        append_log(f"pandas.read_html(lxml) failed ({exc}); trying bs4/html5lib", "WARN")
        try:
            raw_tables = pd.read_html(StringIO(resp.text), flavor="bs4")
        except Exception as exc2:  # noqa: BLE001
            append_log(f"pandas.read_html(bs4) also failed ({exc2}); parsing tables with BeautifulSoup", "WARN")
            raw_tables = []
            for tbl in soup.find_all("table"):
                rows = []
                for tr in tbl.find_all("tr"):
                    cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                    if cells:
                        rows.append(cells)
                if len(rows) >= 2:
                    header, body = rows[0], rows[1:]
                    # Guard against ragged rows
                    n = len(header)
                    body = [r + [""] * (n - len(r)) for r in body]
                    raw_tables.append(pd.DataFrame(body, columns=header))

    for i, table in enumerate(raw_tables):
        table = clean_columns(table)
        table["source_table_index"] = i
        table["retrieved_at_ist"] = now_ist_str()
        table["source_url"] = WOWA_URL
        path = WOWA_DIR / f"table_{i}.csv"
        table.to_csv(path, index=False)
        tables.append(
            {
                "index": i,
                "rows": int(len(table)),
                "columns": list(map(str, table.columns)),
                "path": str(path.name),
            }
        )
        append_log(f"WOWA table {i}: {len(table)} rows, columns={list(table.columns)}")

    # Identify the main REIT list table (expects a symbol / ticker column).
    main = None
    for i, table in enumerate(raw_tables):
        cols = " ".join(map(str, table.columns)).lower()
        if any(k in cols for k in ("symbol", "ticker", "yield", "reit")):
            main = clean_columns(table)
            main["source_table_index"] = i
            main["retrieved_at_ist"] = now_ist_str()
            main["source_url"] = WOWA_URL
            main.to_csv(WOWA_DIR / "canadian_reits_table.csv", index=False)
            break
    if main is None and raw_tables:
        clean_columns(raw_tables[0]).to_csv(WOWA_DIR / "canadian_reits_table.csv", index=False)

    write_json(
        WOWA_DIR / "collection_summary.json",
        {
            "retrieved_at_ist": now_ist_str(),
            "url": WOWA_URL,
            "http_status": resp.status_code,
            "title": title,
            "html_bytes": len(resp.content),
            "n_tables": len(tables),
            "tables": tables,
            "staleness_notes": staleness_notes[:8],
            "warning": (
                "The WOWA page historically carries a last-updated date in 2021-2022. "
                "Treat yields and prices as a sector snapshot with a stale as-of date, "
                "not as current market data. Cross-check against yfinance."
            ),
        },
    )
    append_log(f"WOWA web data collection finished: {len(tables)} tables")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
