#!/usr/bin/env python3
"""Collect SmartCentres IR page metrics, distribution table, and key PDFs.

Figures are taken only from the issuer website or the downloaded PDFs.
If a figure cannot be read reliably, it is left blank and logged — never invented.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup
from pypdf import PdfReader

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (  # noqa: E402
    SC_DIR,
    SMARTCENTRES_HOME,
    SMARTCENTRES_INVESTORS,
    SMARTCENTRES_KEY_DOCS,
)
from utils import (  # noqa: E402
    append_log,
    ensure_dirs,
    http_get,
    now_ist_str,
    request_session,
    write_json,
)


def save_html(session, url: str, filename: str) -> Path:
    resp = http_get(url, session=session, timeout=90)
    path = SC_DIR / filename
    path.write_bytes(resp.content)
    append_log(f"Saved {url} -> {filename} ({len(resp.content)} bytes, HTTP {resp.status_code})")
    return path


def parse_investors_page(html: str, url: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    soup = BeautifulSoup(html, "lxml")
    retrieved = now_ist_str()
    metrics = []

    slider = soup.select_one("div.info-slider")
    if slider:
        # Each slide is typically a value plus a short label.
        slides = slider.select(".item, .owl-item, .info-item, div")
        # Fall back to the concatenated text if slide items are awkward.
        text = re.sub(r"\s+", " ", slider.get_text(" ", strip=True))
        metrics.append(
            {
                "metric": "ir_page_kpi_strip_raw",
                "value": text,
                "unit": "",
                "period_or_as_of": "as published on IR page (undated on-page; retrieved date applies)",
                "source_url": url,
                "source_location": "div.info-slider",
                "retrieved_at_ist": retrieved,
                "notes": "Raw KPI strip. Assets in this strip may differ slightly from the overview paragraph.",
            }
        )
        patterns = [
            (r"(\d+)\s+Properties", "number_of_properties", "count"),
            (r"(\d+)\s+Walmart-anchored", "walmart_anchored_centres", "count"),
            (r"\$\s*([0-9.]+)\s*B\s+In Assets", "total_assets_headline", "CAD billions"),
            (r"([0-9,]+)\s+Acres of land", "acres_of_land", "acres"),
            (r"([0-9.]+)\s*M\s*SF", "gross_leasable_area", "million sq ft"),
            (r"([0-9.]+)\s*%\s+Occupancy Rate", "occupancy_rate", "percent"),
        ]
        for pat, metric, unit in patterns:
            m = re.search(pat, text, flags=re.I)
            if m:
                metrics.append(
                    {
                        "metric": metric,
                        "value": m.group(1).replace(",", ""),
                        "unit": unit,
                        "period_or_as_of": "as published on IR page (undated on-page; retrieved date applies)",
                        "source_url": url,
                        "source_location": "div.info-slider",
                        "retrieved_at_ist": retrieved,
                        "notes": "",
                    }
                )

    # Corporate overview paragraph — record it verbatim because assets are worded as $12.1 Billion.
    overview = soup.find(string=re.compile(r"strategically located properties", re.I))
    if overview:
        parent = overview
        for _ in range(6):
            if parent.parent:
                parent = parent.parent
        para = re.sub(r"\s+", " ", parent.get_text(" ", strip=True))
        # Keep the paragraph starting at CORPORATE OVERVIEW if present.
        cut = para.find("SmartCentres Real Estate Investment Trust is")
        if cut != -1:
            para = para[cut:]
        metrics.append(
            {
                "metric": "corporate_overview_paragraph",
                "value": para[:1500],
                "unit": "",
                "period_or_as_of": "as published on IR page (undated on-page; retrieved date applies)",
                "source_url": url,
                "source_location": "Corporate overview paragraph",
                "retrieved_at_ist": retrieved,
                "notes": "Issuer prose on the same page; assets may be worded differently than the KPI strip.",
            }
        )

    # Distributions table
    dist_rows = []
    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True) for th in table.find_all("th")]
        header_blob = " ".join(headers).lower()
        if "record date" in header_blob or (headers and "period" in header_blob and "amount" in header_blob):
            for tr in table.find_all("tr"):
                cells = [td.get_text(" ", strip=True) for td in tr.find_all(["td", "th"])]
                if len(cells) >= 4 and cells[0].lower() != "period":
                    dist_rows.append(
                        {
                            "period": cells[0],
                            "record_date": cells[1],
                            "payable_date": cells[2],
                            "amount_cad_per_unit": cells[3].replace("$", "").strip(),
                            "source_url": url,
                            "retrieved_at_ist": retrieved,
                        }
                    )
            break

    # Analyst coverage (useful context, not a fundamental).
    analysts = []
    for table in soup.find_all("table"):
        headers = [th.get_text(" ", strip=True).lower() for th in table.find_all("th")]
        if headers and "firm" in headers and "name" in headers:
            for tr in table.find_all("tr")[1:]:
                cells = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
                if len(cells) >= 2:
                    analysts.append(
                        {
                            "firm": cells[0],
                            "name": cells[1],
                            "phone": cells[2] if len(cells) > 2 else "",
                            "email": cells[3] if len(cells) > 3 else "",
                            "source_url": url,
                            "retrieved_at_ist": retrieved,
                        }
                    )

    return pd.DataFrame(metrics), pd.DataFrame(dist_rows), pd.DataFrame(analysts)


def download_pdf(session, url: str, dest: Path) -> dict:
    if dest.exists() and dest.stat().st_size > 1000:
        append_log(f"PDF already present, skipping download: {dest.name}")
        return {"url": url, "path": dest.name, "bytes": dest.stat().st_size, "status": "cached"}
    resp = http_get(url, session=session, timeout=180)
    dest.write_bytes(resp.content)
    ctype = resp.headers.get("Content-Type", "")
    if "pdf" not in ctype.lower() and not resp.content.startswith(b"%PDF"):
        append_log(f"WARNING: {url} does not look like a PDF (content-type={ctype}, size={len(resp.content)})", "WARN")
    append_log(f"Downloaded {dest.name} ({len(resp.content)} bytes)")
    return {"url": url, "path": dest.name, "bytes": len(resp.content), "status": "downloaded", "content_type": ctype}


def extract_pdf_text(pdf_path: Path, text_path: Path, max_pages: int | None = None) -> dict:
    try:
        reader = PdfReader(str(pdf_path))
        n_pages = len(reader.pages)
        chunks = []
        errors = 0
        limit = n_pages if max_pages is None else min(n_pages, max_pages)
        for i in range(limit):
            try:
                page_text = reader.pages[i].extract_text() or ""
            except Exception as exc:  # noqa: BLE001
                errors += 1
                page_text = f"[PAGE {i+1} EXTRACT ERROR: {exc}]\n"
            chunks.append(f"\n\n----- PAGE {i+1} of {n_pages} -----\n{page_text}")
        text_path.write_text("".join(chunks), encoding="utf-8")
        append_log(f"Extracted text from {pdf_path.name}: {n_pages} pages, {errors} page errors, {text_path.stat().st_size} chars")
        return {"pages": n_pages, "page_errors": errors, "text_bytes": text_path.stat().st_size, "ok": True}
    except Exception as exc:  # noqa: BLE001
        append_log(f"PDF text extraction failed for {pdf_path.name}: {exc}", "ERROR")
        text_path.write_text(f"EXTRACT FAILED: {exc}\n", encoding="utf-8")
        return {"pages": None, "page_errors": None, "ok": False, "error": str(exc)}


def main() -> int:
    ensure_dirs(SC_DIR / "pdfs", SC_DIR / "text")
    session = request_session()
    append_log("SmartCentres collection started")

    home_path = save_html(session, SMARTCENTRES_HOME, "homepage.html")
    ir_path = save_html(session, SMARTCENTRES_INVESTORS, "investors.html")
    ir_html = ir_path.read_text(encoding="utf-8", errors="replace")

    metrics, distributions, analysts = parse_investors_page(ir_html, SMARTCENTRES_INVESTORS)
    metrics.to_csv(SC_DIR / "ir_page_metrics.csv", index=False)
    distributions.to_csv(SC_DIR / "distributions_2026.csv", index=False)
    if not analysts.empty:
        analysts.to_csv(SC_DIR / "analyst_coverage.csv", index=False)
    append_log(f"Parsed {len(metrics)} IR metrics, {len(distributions)} distribution rows, {len(analysts)} analysts")

    doc_rows = []
    for doc in SMARTCENTRES_KEY_DOCS:
        dest = SC_DIR / "pdfs" / doc["filename"]
        try:
            result = download_pdf(session, doc["url"], dest)
            text_info = extract_pdf_text(dest, SC_DIR / "text" / (doc["filename"].replace(".pdf", ".txt")))
            doc_rows.append(
                {
                    **doc,
                    **result,
                    **{f"text_{k}": v for k, v in text_info.items()},
                    "retrieved_at_ist": now_ist_str(),
                }
            )
        except Exception as exc:  # noqa: BLE001
            append_log(f"Failed to collect {doc['filename']}: {exc}", "ERROR")
            doc_rows.append({**doc, "status": "failed", "error": str(exc), "retrieved_at_ist": now_ist_str()})

    pd.DataFrame(doc_rows).to_csv(SC_DIR / "document_index.csv", index=False)
    write_json(
        SC_DIR / "collection_summary.json",
        {
            "retrieved_at_ist": now_ist_str(),
            "home": SMARTCENTRES_HOME,
            "investors": SMARTCENTRES_INVESTORS,
            "homepage_bytes": home_path.stat().st_size,
            "investors_bytes": ir_path.stat().st_size,
            "documents": doc_rows,
            "notes": [
                "SEDAR+ was not used for automated web data collection (filings portal typically blocks automated access).",
                "All figures in ir_page_metrics.csv come from the public IR page.",
                "PDF-derived fundamentals are written later from the extracted text only; no figures are invented.",
                "The IR page KPI strip and overview paragraph may quote slightly different asset totals; both were retained.",
            ],
        },
    )
    append_log("SmartCentres collection finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
