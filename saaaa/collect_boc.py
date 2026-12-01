#!/usr/bin/env python3
"""Download Bank of Canada Valet policy rate, bond yields, CPI and USD/CAD."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import (  # noqa: E402
    BOC_BASE,
    BOC_DAILY_SERIES,
    BOC_DIR,
    BOC_MONTHLY_SERIES,
    HISTORY_END,
    HISTORY_START,
)
from utils import append_log, ensure_dirs, http_get, now_ist_str, request_session, write_json  # noqa: E402

TERMS_URL = "https://www.bankofcanada.ca/terms/"


def fetch_series_meta(session, series_id: str) -> dict:
    url = f"{BOC_BASE}/series/{series_id}"
    resp = http_get(url, session=session, timeout=60)
    data = resp.json()
    write_json(BOC_DIR / f"meta_{series_id.replace('.', '_')}.json", data)
    return data


def fetch_observations(session, series_ids: list[str], start: str, end: str) -> dict:
    joined = ",".join(series_ids)
    url = f"{BOC_BASE}/observations/{joined}/json"
    params = {"start_date": start, "end_date": end}
    resp = http_get(url, session=session, timeout=120, params=params)
    return resp.json()


def observations_to_frames(payload: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows_long = []
    rows_wide = []
    for obs in payload.get("observations", []):
        day = obs.get("d")
        wide = {"date": day}
        for key, val in obs.items():
            if key == "d":
                continue
            value = None
            if isinstance(val, dict):
                raw = val.get("v")
                value = None if raw in (None, "") else float(raw)
            wide[key] = value
            rows_long.append({"date": day, "series_id": key, "value": value})
        rows_wide.append(wide)
    return pd.DataFrame(rows_wide), pd.DataFrame(rows_long)


def describe_gap_days(wide: pd.DataFrame, series_id: str) -> dict:
    if wide.empty or series_id not in wide.columns:
        return {"series_id": series_id, "missing_obs": None, "note": "series missing"}
    s = wide[["date", series_id]].copy()
    s["date"] = pd.to_datetime(s["date"])
    missing = int(s[series_id].isna().sum())
    return {
        "series_id": series_id,
        "observations": int(len(s)),
        "non_null": int(s[series_id].notna().sum()),
        "missing_obs": missing,
        "date_min": str(s["date"].min().date()) if len(s) else None,
        "date_max": str(s["date"].max().date()) if len(s) else None,
    }


def main() -> int:
    ensure_dirs(BOC_DIR)
    append_log(f"Bank of Canada Valet collection started for {HISTORY_START} to {HISTORY_END}")
    session = request_session()
    session.headers["Accept"] = "application/json"

    meta = {}
    for series_id, label in {**BOC_DAILY_SERIES, **BOC_MONTHLY_SERIES}.items():
        try:
            payload = fetch_series_meta(session, series_id)
            details = payload.get("seriesDetails") or {}
            meta[series_id] = {
                "requested_label": label,
                "api_label": details.get("label"),
                "description": details.get("description"),
                "metadata": details.get("metadata"),
                "terms": (payload.get("terms") or {}).get("url", TERMS_URL),
            }
            append_log(f"Valet meta {series_id}: {details.get('label')}")
        except Exception as exc:  # noqa: BLE001
            append_log(f"Valet meta failed for {series_id}: {exc}", "ERROR")
            meta[series_id] = {"error": str(exc), "requested_label": label}

    # Daily block
    daily_json = fetch_observations(session, list(BOC_DAILY_SERIES), HISTORY_START, HISTORY_END)
    write_json(BOC_DIR / "observations_daily_raw.json", daily_json)
    daily_wide, daily_long = observations_to_frames(daily_json)
    daily_wide.to_csv(BOC_DIR / "boc_daily_wide.csv", index=False)
    daily_long.to_csv(BOC_DIR / "boc_daily_long.csv", index=False)

    # Also store the official CSV snapshot for auditability.
    csv_ids = ",".join(BOC_DAILY_SERIES)
    csv_url = f"{BOC_BASE}/observations/{csv_ids}/csv"
    csv_resp = http_get(csv_url, session=session, params={"start_date": HISTORY_START, "end_date": HISTORY_END})
    (BOC_DIR / "boc_daily_official.csv").write_bytes(csv_resp.content)

    monthly_json = fetch_observations(session, list(BOC_MONTHLY_SERIES), HISTORY_START, HISTORY_END)
    write_json(BOC_DIR / "observations_monthly_raw.json", monthly_json)
    monthly_wide, monthly_long = observations_to_frames(monthly_json)
    monthly_wide.to_csv(BOC_DIR / "boc_monthly_wide.csv", index=False)
    monthly_long.to_csv(BOC_DIR / "boc_monthly_long.csv", index=False)
    csv_ids = ",".join(BOC_MONTHLY_SERIES)
    csv_url = f"{BOC_BASE}/observations/{csv_ids}/csv"
    csv_resp = http_get(csv_url, session=session, params={"start_date": HISTORY_START, "end_date": HISTORY_END})
    (BOC_DIR / "boc_monthly_official.csv").write_bytes(csv_resp.content)

    coverage = [describe_gap_days(daily_wide, s) for s in BOC_DAILY_SERIES]
    coverage += [describe_gap_days(monthly_wide, s) for s in BOC_MONTHLY_SERIES]
    write_json(
        BOC_DIR / "collection_summary.json",
        {
            "retrieved_at_ist": now_ist_str(),
            "start": HISTORY_START,
            "end": HISTORY_END,
            "terms": TERMS_URL,
            "api": BOC_BASE,
            "series_meta": meta,
            "coverage": coverage,
            "daily_rows": int(len(daily_wide)),
            "monthly_rows": int(len(monthly_wide)),
        },
    )
    append_log(
        f"Valet finished: {len(daily_wide)} daily rows, {len(monthly_wide)} monthly CPI rows"
    )
    # Log latest headline macro values for the collection report.
    if not daily_wide.empty:
        last = daily_wide.dropna(how="all", subset=list(BOC_DAILY_SERIES)).tail(1)
        append_log(f"Valet latest daily row: {last.to_dict(orient='records')}")
    if not monthly_wide.empty:
        last = monthly_wide.tail(1)
        append_log(f"Valet latest monthly CPI row: {last.to_dict(orient='records')}")

    # FXUSDCAD (daily average) begins in 2017 in Valet. The discontinued noon series
    # IEXE0101 covers 2015 through April 2017 and is saved as a documented supplement.
    # The two series are not methodologically identical (noon vs daily average).
    try:
        noon_meta = fetch_series_meta(session, "IEXE0101")
        noon_json = fetch_observations(session, ["IEXE0101"], HISTORY_START, HISTORY_END)
        write_json(BOC_DIR / "observations_iexe0101_raw.json", noon_json)
        noon_wide, noon_long = observations_to_frames(noon_json)
        noon_wide.to_csv(BOC_DIR / "boc_fx_iexe0101_noon.csv", index=False)
        append_log(
            f"Valet IEXE0101 (USD noon, discontinued) rows={len(noon_wide)} "
            f"{noon_wide['date'].min() if not noon_wide.empty else None} to "
            f"{noon_wide['date'].max() if not noon_wide.empty else None}"
        )
        fx = daily_wide[["date", "FXUSDCAD"]].copy()
        noon = noon_wide.rename(columns={"IEXE0101": "usd_cad_noon"}) if not noon_wide.empty else pd.DataFrame(columns=["date", "usd_cad_noon"])
        combined = pd.merge(fx, noon, on="date", how="outer").sort_values("date")
        def pick(row):
            if pd.notna(row.get("FXUSDCAD")):
                return row["FXUSDCAD"], "FXUSDCAD"
            if pd.notna(row.get("usd_cad_noon")):
                return row["usd_cad_noon"], "IEXE0101"
            return pd.NA, ""
        picked = combined.apply(lambda r: pick(r), axis=1, result_type="expand")
        combined["usd_cad"] = picked[0]
        combined["fx_source_series"] = picked[1]
        combined["note"] = combined["fx_source_series"].map(
            {
                "FXUSDCAD": "Valet daily average USD/CAD",
                "IEXE0101": "Valet USD noon rate (discontinued; used only when FXUSDCAD is unavailable)",
            }
        ).fillna("")
        combined.to_csv(BOC_DIR / "boc_fx_combined.csv", index=False)
        append_log(
            f"Wrote boc_fx_combined.csv with {combined['usd_cad'].notna().sum()} FX values; "
            f"sources={combined['fx_source_series'].value_counts().to_dict()}"
        )
    except Exception as exc:  # noqa: BLE001
        append_log(f"Supplementary IEXE0101 FX series failed: {exc}", "WARN")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
