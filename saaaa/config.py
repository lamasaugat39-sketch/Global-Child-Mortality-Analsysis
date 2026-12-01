"""Shared paths, tickers, and source settings for BSMM.8730 data collection."""

from __future__ import annotations

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
YF_DIR = RAW_DIR / "yfinance"
BOC_DIR = RAW_DIR / "boc"
WOWA_DIR = RAW_DIR / "wowa"
SC_DIR = RAW_DIR / "smartcentres"
LOG_DIR = ROOT / "logs"
DOCS_DIR = ROOT / "docs"

# Collect the longest available history, and require coverage from at least this date.
HISTORY_START = "2015-01-01"
HISTORY_END = date.today().isoformat()

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 "
    "BSMM8730-academic-research/1.0"
)

# yfinance tickers. Yahoo uses a hyphen in unit-trust symbols (SRU-UN.TO), not a dot.
TICKERS = {
    "SRU-UN.TO": {
        "name": "SmartCentres Real Estate Investment Trust",
        "role": "target",
        "exchange": "TSX",
        "tsx_symbol": "SRU.UN",
    },
    "REI-UN.TO": {
        "name": "RioCan Real Estate Investment Trust",
        "role": "peer",
        "exchange": "TSX",
        "tsx_symbol": "REI.UN",
    },
    "CHP-UN.TO": {
        "name": "Choice Properties Real Estate Investment Trust",
        "role": "peer",
        "exchange": "TSX",
        "tsx_symbol": "CHP.UN",
    },
    "FCR-UN.TO": {
        "name": "First Capital Real Estate Investment Trust",
        "role": "peer",
        "exchange": "TSX",
        "tsx_symbol": "FCR.UN",
    },
    "CRT-UN.TO": {
        "name": "CT Real Estate Investment Trust",
        "role": "peer",
        "exchange": "TSX",
        "tsx_symbol": "CRT.UN",
    },
    "XRE.TO": {
        "name": "iShares S&P/TSX Capped REIT Index ETF",
        "role": "sector_benchmark",
        "exchange": "TSX",
        "tsx_symbol": "XRE",
    },
    "^GSPTSE": {
        "name": "S&P/TSX Composite Index",
        "role": "equity_benchmark",
        "exchange": "TSX",
        "tsx_symbol": "TXCX",
    },
}

# Bank of Canada Valet series, confirmed via /valet/series/{id} on collection day.
BOC_DAILY_SERIES = {
    "V39079": "Target for the overnight rate (policy interest rate), percent",
    "BD.CDN.5YR.DQ.YLD": "Government of Canada 5-year benchmark bond yield, percent",
    "BD.CDN.10YR.DQ.YLD": "Government of Canada 10-year benchmark bond yield, percent",
    "FXUSDCAD": "USD/CAD daily average exchange rate (CAD per USD)",
}

BOC_MONTHLY_SERIES = {
    "V41690973": "Total CPI, index 2002=100",
    "STATIC_TOTALCPICHANGE": "Total CPI, percentage change year-over-year (unadjusted)",
}

BOC_BASE = "https://www.bankofcanada.ca/valet"
WOWA_URL = "https://wowa.ca/reit-canada"
SMARTCENTRES_HOME = "https://smartcentres.com/"
SMARTCENTRES_INVESTORS = "https://smartcentres.com/investors/"

# Priority investor documents to download (not governance policies).
SMARTCENTRES_KEY_DOCS = [
    {
        "filename": "2025-SmartCentres-REIT-Annual-Report.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/04/2025-SmartCentres-REIT-Annual-Report.pdf",
        "label": "2025 Annual Report (includes year-end MD&A)",
        "period": "FY2025 / 31 Dec 2025",
    },
    {
        "filename": "2026-11-04-Q3-2026-Press-Release.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/11/2026-11-04-Q3-2026-Press-Release.pdf",
        "label": "Q3 2026 press release",
        "period": "Q3 2026 / 30 Sep 2026",
    },
    {
        "filename": "2026-Q3-MDA.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/11/2026-Q3-MDA.pdf",
        "label": "Q3 2026 Management's Discussion and Analysis",
        "period": "Q3 2026 / 30 Sep 2026",
    },
    {
        "filename": "2026-Q3-Financial-Statements.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/11/2026-Q3-Financial-Statements.pdf",
        "label": "Q3 2026 condensed consolidated financial statements",
        "period": "Q3 2026 / 30 Sep 2026",
    },
    {
        "filename": "2026-Q3-Investor-Presentation.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/05/2026-Q3-Investor-Presentation.pdf",
        "label": "Q3 2026 investor presentation (URL path is /2026/05/ as published on the IR page)",
        "period": "Q3 2026 / 30 Sep 2026",
    },
    {
        "filename": "2026-Q2-MDA.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/08/2026-Q2-MDA.pdf",
        "label": "Q2 2026 Management's Discussion and Analysis",
        "period": "Q2 2026 / 30 Jun 2026",
    },
    {
        "filename": "2026-02-11-2025-Q4-Press-Release.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/02/2026-02-11-2025-Q4-Press-Release-1.pdf",
        "label": "Q4 / year-end 2025 press release",
        "period": "FY2025 / 31 Dec 2025",
    },
    {
        "filename": "2026-11-17-November-2026-Distributions.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/11/2026-11-17-November-2026-Distributions.pdf",
        "label": "November 2026 distribution announcement",
        "period": "Nov 2026",
    },
    {
        "filename": "2025-SmartCentres-AIF.pdf",
        "url": "https://smartcentres.com/wp-content/uploads/2026/03/2025-SmartCentres-AIF.pdf",
        "label": "2025 Annual Information Form",
        "period": "FY2025",
    },
]

INFO_SNAPSHOT_FIELDS = [
    "symbol",
    "shortName",
    "longName",
    "quoteType",
    "currency",
    "exchange",
    "fullExchangeName",
    "marketCap",
    "enterpriseValue",
    "currentPrice",
    "regularMarketPrice",
    "previousClose",
    "open",
    "dayHigh",
    "dayLow",
    "fiftyTwoWeekHigh",
    "fiftyTwoWeekLow",
    "fiftyDayAverage",
    "twoHundredDayAverage",
    "volume",
    "averageVolume",
    "averageDailyVolume10Day",
    "dividendYield",
    "yield",
    "trailingAnnualDividendRate",
    "trailingAnnualDividendYield",
    "dividendRate",
    "exDividendDate",
    "lastDividendValue",
    "lastDividendDate",
    "payoutRatio",
    "beta",
    "trailingPE",
    "forwardPE",
    "priceToBook",
    "bookValue",
    "enterpriseToRevenue",
    "enterpriseToEbitda",
    "profitMargins",
    "operatingMargins",
    "returnOnAssets",
    "returnOnEquity",
    "revenuePerShare",
    "totalRevenue",
    "ebitda",
    "totalCash",
    "totalDebt",
    "debtToEquity",
    "freeCashflow",
    "operatingCashflow",
    "sharesOutstanding",
    "floatShares",
    "impliedSharesOutstanding",
    "numberOfAnalystOpinions",
    "targetMeanPrice",
    "targetHighPrice",
    "targetLowPrice",
    "recommendationKey",
    "website",
    "industry",
    "sector",
    "longBusinessSummary",
]
