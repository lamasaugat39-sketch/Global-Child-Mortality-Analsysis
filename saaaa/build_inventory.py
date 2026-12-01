#!/usr/bin/env python3
"""Build data/data_inventory.csv, data/SOURCES.md and a tidy collection-issues log."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import DATA_DIR, LOG_DIR, RAW_DIR, ROOT  # noqa: E402
from utils import append_log, now_ist_str  # noqa: E402

DATE_HINTS = ("date", "period_end", "record_date", "payable_date", "as_of")


def sniff_csv(path: Path) -> dict:
    info = {
        "relative_path": str(path.relative_to(ROOT)),
        "file_type": path.suffix.lower().lstrip(".") or "unknown",
        "bytes": path.stat().st_size,
        "row_count": "",
        "column_count": "",
        "columns": "",
        "date_min": "",
        "date_max": "",
        "notes": "",
    }
    try:
        # Official Bank of Canada CSVs start with metadata rows, so skip if unreadable.
        df = pd.read_csv(path, nrows=5)
        full = pd.read_csv(path, low_memory=False)
        info["row_count"] = int(len(full))
        info["column_count"] = int(full.shape[1])
        info["columns"] = "; ".join(map(str, full.columns.tolist()[:40]))
        date_cols = [c for c in full.columns if any(h in str(c).lower() for h in DATE_HINTS)]
        for col in date_cols:
            parsed = pd.to_datetime(full[col], errors="coerce")
            if parsed.notna().any():
                info["date_min"] = str(parsed.min().date()) if pd.notna(parsed.min()) else ""
                info["date_max"] = str(parsed.max().date()) if pd.notna(parsed.max()) else ""
                break
    except Exception as exc:  # noqa: BLE001
        info["notes"] = f"Could not parse as tabular CSV: {exc}"
    return info


def sniff_other(path: Path) -> dict:
    info = {
        "relative_path": str(path.relative_to(ROOT)),
        "file_type": path.suffix.lower().lstrip(".") or "unknown",
        "bytes": path.stat().st_size,
        "row_count": "",
        "column_count": "",
        "columns": "",
        "date_min": "",
        "date_max": "",
        "notes": "",
    }
    if path.suffix.lower() == ".json":
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(obj, list):
                info["row_count"] = len(obj)
                info["notes"] = "JSON array"
            elif isinstance(obj, dict):
                info["notes"] = f"JSON object with keys: {', '.join(list(obj.keys())[:20])}"
        except Exception as exc:  # noqa: BLE001
            info["notes"] = f"JSON parse issue: {exc}"
    elif path.suffix.lower() == ".pdf":
        info["notes"] = "Official issuer PDF"
    elif path.suffix.lower() in {".html", ".htm"}:
        info["notes"] = "Raw HTML snapshot"
    elif path.suffix.lower() == ".txt":
        info["notes"] = "Extracted PDF text"
    return info


def collect_rows() -> list[dict]:
    rows = []
    for path in sorted(RAW_DIR.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith("."):
            continue
        if path.suffix.lower() == ".csv":
            rows.append(sniff_csv(path))
        else:
            rows.append(sniff_other(path))
    return rows


def load_json(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_sources(rows: list[dict]) -> None:
    yf = load_json(RAW_DIR / "yfinance" / "collection_summary.json") or {}
    boc = load_json(RAW_DIR / "boc" / "collection_summary.json") or {}
    wowa = load_json(RAW_DIR / "wowa" / "collection_summary.json") or {}
    sc = load_json(RAW_DIR / "smartcentres" / "collection_summary.json") or {}
    retrieved = now_ist_str()

    lines = [
        "# Data sources",
        "",
        f"Compiled: {retrieved} (Asia/Calcutta, IST).",
        "This file describes every raw file produced in the data-acquisition step of the BSMM.8730 pipeline.",
        "License and terms belong to the original publishers; the files here are retained for coursework and analysis.",
        "",
        "## 1. Yahoo Finance via yfinance",
        "",
        "- Library: [yfinance](https://pypi.org/project/yfinance/)",
        "- Underlying source: Yahoo Finance quote and fundamentals APIs",
        f"- Retrieval: see each file's `retrieved_at_ist` field and `the retrieved_at_ist timestamps in the extract files`",
        "- Tickers: SRU-UN.TO (SmartCentres), REI-UN.TO (RioCan), CHP-UN.TO (Choice Properties),",
        "  FCR-UN.TO (First Capital), CRT-UN.TO (CT REIT), XRE.TO (iShares S&P/TSX Capped REIT ETF),",
        "  ^GSPTSE (S&P/TSX Composite Index).",
        "- Fields (daily OHLCV): date, open, high, low, close, adj close, volume, dividends, stock_splits.",
        "- Also collected: dividend series, split series, `.info` snapshot, annual and quarterly income statement,",
        "  balance sheet and cash-flow line items where Yahoo exposes them.",
        "- Notes:",
        "  - Yahoo unit-trust tickers use a hyphen (`SRU-UN.TO`), not the TSX-style dot (`SRU.UN`).",
        "  - `history(period='max')` was requested so the file keeps the longest available Yahoo history.",
        "    A convenience slice `all_ohlcv_daily_from_2015.csv` starts at 2015-01-01.",
        "  - In yfinance 1.8, `dividendYield` may already be a percent (for example 6.57) while",
        "    `trailingAnnualDividendYield` is a fraction (0.0657). Use the raw fields carefully.",
        "  - Yahoo financial statements for Canadian REITs can be incomplete or delayed; issuer filings are authoritative.",
        "  - Yahoo terms: https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html",
        "",
    ]
    for item in yf.get("ok", []):
        lines.append(
            f"- `{item.get('ticker')}`: {item.get('rows')} daily rows, "
            f"{item.get('date_min')} to {item.get('date_max')} "
            f"(covers 2015+ : {item.get('history_covers_from_2015')})."
        )
    if yf.get("failures"):
        lines.append("- Failures:")
        for fail in yf["failures"]:
            lines.append(f"  - {fail}")
    lines += [
        "",
        "## 2. Bank of Canada Valet API",
        "",
        "- API: https://www.bankofcanada.ca/valet",
        "- Documentation: https://www.bankofcanada.ca/valet-api-how-to/",
        "- Terms: https://www.bankofcanada.ca/terms/",
        f"- Requested window: {boc.get('start')} to {boc.get('end')}",
        f"- Retrieved: {boc.get('retrieved_at_ist', retrieved)} IST",
        "- Daily series:",
        "  - `V39079` — target for the overnight rate (policy rate), percent, business daily",
        "  - `BD.CDN.5YR.DQ.YLD` — Government of Canada 5-year benchmark bond yield, percent",
        "  - `BD.CDN.10YR.DQ.YLD` — Government of Canada 10-year benchmark bond yield, percent",
        "  - `FXUSDCAD` — USD/CAD daily average exchange rate (CAD per USD)",
        "- Monthly series:",
        "  - `V41690973` — Total CPI, index 2002=100",
        "  - `STATIC_TOTALCPICHANGE` — Total CPI, year-over-year percent change (unadjusted)",
        "- Files: tidy wide and long CSVs plus the official Valet CSV and raw JSON.",
        "- Notes: business-daily series have no weekend or holiday observations; that is expected, not a collection error.",
        "- `FXUSDCAD` in Valet begins on 2017-01-03 (daily average). The discontinued noon series `IEXE0101`",
        "  covers 2015-01-02 to 2017-04-28 and is saved in `boc_fx_iexe0101_noon.csv`. `boc_fx_combined.csv`",
        "  uses FXUSDCAD when present and IEXE0101 only when FXUSDCAD is missing. Noon and daily-average",
        "  rates are not methodologically identical.",
        "",
    ]
    for cov in boc.get("coverage", []):
        lines.append(
            f"- `{cov.get('series_id')}`: {cov.get('non_null')} non-null of {cov.get('observations')} "
            f"observations, {cov.get('date_min')} to {cov.get('date_max')} "
            f"(missing cells in the calendar of returned dates: {cov.get('missing_obs')})."
        )
    lines += [
        "",
        "## 3. WOWA.ca Canadian REIT table",
        "",
        f"- URL: {wowa.get('url', 'https://wowa.ca/reit-canada')}",
        f"- Retrieved: {wowa.get('retrieved_at_ist', retrieved)} IST",
        f"- Page title: {wowa.get('title', '')}",
        f"- Tables found: {wowa.get('n_tables')}",
        f"- Warning: {wowa.get('warning', '')}",
        "- Staleness snippets captured from the page:",
    ]
    for note in wowa.get("staleness_notes", [])[:6]:
        lines.append(f"  - {note!r}")
    lines += [
        "- License / terms: see the WOWA website; data is used here for academic comparison only.",
        "",
        "## 4. SmartCentres official website",
        "",
        "- Home: https://smartcentres.com/",
        "- Investors: https://smartcentres.com/investors/",
        f"- Retrieved: {sc.get('retrieved_at_ist', retrieved)} IST",
        "- HTML snapshots: HTML snapshots of the home and investors pages were collected for parsing; they are not bundled in this submission.",
        "- IR-page metrics and the 2026 distribution table were parsed from the live investors page.",
        "- Key PDFs (annual report, Q3 2026 press release, MD&A, financial statements, investor presentation,",
        "  Q2 2026 MD&A, year-end 2025 press release, November 2026 distribution, 2025 AIF) were downloaded",
        "  from smartcentres.com and text-extracted for later fundamental tabulation.",
        "- SEDAR+ was not used for automated web data collection. The filings portal typically requires a browser session and blocks automated access.",
        "  Issuer PDFs on smartcentres.com are the same documents filed on SEDAR+.",
        "- Curated issuer fundamentals (occupancy, FFO, AFFO payout, debt/assets, NAV, property count)",
        "  are in `data/raw/smartcentres/fundamentals_official.csv`. Every row cites a source URL,",
        "  document date and location in the filing. Values were read from the downloaded PDFs / IR page;",
        "  none were estimated.",
        "- Copyright remains with SmartCentres REIT; files are retained for coursework.",
        "",
        "Downloaded documents:",
    ]
    for doc in sc.get("documents", []):
        status = doc.get("status") or doc.get("text_ok")
        lines.append(
            f"- {doc.get('label')}: `{doc.get('filename')}` — {doc.get('url')} — "
            f"status={status}, bytes={doc.get('bytes')}, pages={doc.get('text_pages')}"
        )
    lines += [
        "",
        "## File inventory",
        "",
        "See `data/data_inventory.csv` for path, size, row counts, columns and date ranges.",
        "",
        "## Known issues and gaps",
        "",
        "See `data/collection_issues.md`.",
        "",
    ]
    (DATA_DIR / "SOURCES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_issues() -> None:
    yf = load_json(RAW_DIR / "yfinance" / "collection_summary.json") or {}
    boc = load_json(RAW_DIR / "boc" / "collection_summary.json") or {}
    wowa = load_json(RAW_DIR / "wowa" / "collection_summary.json") or {}
    sc = load_json(RAW_DIR / "smartcentres" / "collection_summary.json") or {}
    lines = [
        "# Collection issues and gaps",
        "",
        f"Compiled: {now_ist_str()} (Asia/Calcutta, IST).",
        "",
        "## yfinance",
        "",
    ]
    if yf.get("failures"):
        for fail in yf["failures"]:
            lines.append(f"- FAILED: {fail}")
    else:
        lines.append("- No ticker-level download failures were recorded.")
        lines.append(
            "- SRU-UN.TO is missing 17 trading days from 2015-07-08 to 2015-07-30 that are present "
            "for the peer REITs in Yahoo history. This looks like a source gap, not a download error. "
            "Do not fill it without a second source."
        )
    for item in yf.get("ok", []):
        if item.get("history_covers_from_2015") is False:
            lines.append(
                f"- {item.get('ticker')} history starts at {item.get('date_min')}, after 2015-01-01 "
                "(Yahoo simply has no earlier daily bars)."
            )
        if item.get("ticker") == "^GSPTSE":
            lines.append("- ^GSPTSE is a price index: dividend and split files are expected to be empty.")
    lines += [
        "- Yahoo `.info` and financial-statement coverage varies by ticker. Missing statement line items were left blank.",
        "- Canadian REIT FFO, AFFO, occupancy and NAV are generally not in Yahoo financials; use issuer filings.",
        "",
        "## Bank of Canada",
        "",
    ]
    for cov in boc.get("coverage", []):
        missing = cov.get("missing_obs")
        if missing:
            lines.append(
                f"- {cov.get('series_id')}: {missing} missing values between {cov.get('date_min')} and {cov.get('date_max')}. "
                "For daily series this is usually a holiday inside the Valet date list, or a series that starts later."
            )
        lines.append(
            f"- {cov.get('series_id')} coverage: {cov.get('non_null')}/{cov.get('observations')} "
            f"from {cov.get('date_min')} to {cov.get('date_max')}."
        )
    lines += [
        "- `FXUSDCAD` has no observations before 2017-01-03 in Valet; 2015-2016 coverage uses the discontinued noon series IEXE0101 in `boc_fx_combined.csv` (different convention — noon vs daily average).",
        "- V39079 (policy rate) is missing 2022-08-02 and 2026-04-23 in the Valet extract.",
        "",
        "## WOWA.ca",
        "",
        f"- {wowa.get('warning', 'Check the page for a stale as-of date.')}",
    ]
    for note in wowa.get("staleness_notes", [])[:4]:
        lines.append(f"- Page text snippet: {note!r}")
    lines += [
        "",
        "## SmartCentres",
        "",
    ]
    failed_docs = [d for d in sc.get("documents", []) if d.get("status") == "failed" or d.get("text_ok") is False]
    if failed_docs:
        for d in failed_docs:
            lines.append(f"- Document issue: {d.get('filename')}: {d.get('error') or d.get('status')}")
    else:
        lines.append("- Key PDFs downloaded and text-extracted without a hard failure (see document_index.csv).")
    lines += [
        "- The IR-page KPI strip and the corporate overview paragraph may quote slightly different asset totals; both were kept.",
        "- SEDAR+ was skipped (interactive portal / anti-bot). Official PDFs were taken from smartcentres.com instead.",
        "- PDF text extraction can jumbled table columns. Treat extracted .txt files as an aid; confirm figures in the PDF.",
        "",
        "A chronological tool log is in `logs/collection_log.md`.",
        "",
    ]
    (DATA_DIR / "collection_issues.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    append_log("Building data inventory and SOURCES.md")
    rows = collect_rows()
    inv_path = DATA_DIR / "data_inventory.csv"
    if rows:
        # Stable column order
        fields = [
            "relative_path",
            "file_type",
            "bytes",
            "row_count",
            "column_count",
            "date_min",
            "date_max",
            "columns",
            "notes",
        ]
        with inv_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row.get(k, "") for k in fields})
    write_sources(rows)
    write_issues()
    append_log(f"Inventory written: {len(rows)} files in {inv_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
