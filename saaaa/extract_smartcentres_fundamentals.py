#!/usr/bin/env python3
"""Write a curated SmartCentres fundamentals table from official documents.

Every value below was read from the issuer PDF text or the IR webpage
saved by collect_smartcentres.py. Nothing is estimated or filled in.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import SC_DIR  # noqa: E402
from utils import append_log, now_ist_str  # noqa: E402

# Source documents (also listed in document_index.csv)
Q3_MDA = {
    "source_document": "Q3 2026 MD&A",
    "source_url": "https://smartcentres.com/wp-content/uploads/2026/11/2026-Q3-MDA.pdf",
    "document_date": "2026-11-04",
    "source_location": "Key Operational, Development and Financial Information (MD&A pp. 1-2 of 2026 Q3 report)",
}
FY2025_AR = {
    "source_document": "2025 Annual Report (year-end MD&A)",
    "source_url": "https://smartcentres.com/wp-content/uploads/2026/04/2025-SmartCentres-REIT-Annual-Report.pdf",
    "document_date": "2026-02-11",
    "source_location": "Key Operational, Development and Financial Information (MD&A in the 2025 annual report)",
}
Q3_MDA_HIGHLIGHTS = {
    **Q3_MDA,
    "source_location": "Highlights for the Three Months Ended September 30, 2026 (MD&A p. 3 of 2026 Q3 report)",
}
IR_PAGE = {
    "source_document": "SmartCentres investors page",
    "source_url": "https://smartcentres.com/investors/",
    "document_date": "",  # undated on the page
    "source_location": "Corporate overview KPI strip and distribution table",
}

ROWS = [
    # ----- Point-in-time portfolio / balance-sheet metrics -----
    # Q3 2026 MD&A columns: Sep 30, 2026 | Dec 31, 2025 | Sep 30, 2025
    ("2026-09-30", "point_in_time", "number_of_properties", 201, "count", Q3_MDA, "Total number of properties with an ownership interest"),
    ("2025-12-31", "point_in_time", "number_of_properties", 198, "count", Q3_MDA, "Same table, year-end 2025 column (matches 2025 annual report)"),
    ("2025-09-30", "point_in_time", "number_of_properties", 197, "count", Q3_MDA, "Same table, year-ago column"),
    ("2024-12-31", "point_in_time", "number_of_properties", 195, "count", FY2025_AR, "Year-end 2024 column"),
    ("2023-12-31", "point_in_time", "number_of_properties", 191, "count", FY2025_AR, "Year-end 2023 column"),
    ("2026-09-30", "point_in_time", "occupancy_in_place_and_committed", 98.2, "percent", Q3_MDA, "Retail, office and industrial; excludes residential and self-storage areas"),
    ("2025-12-31", "point_in_time", "occupancy_in_place_and_committed", 98.6, "percent", Q3_MDA, ""),
    ("2025-09-30", "point_in_time", "occupancy_in_place_and_committed", 98.6, "percent", Q3_MDA, ""),
    ("2024-12-31", "point_in_time", "occupancy_in_place_and_committed", 98.7, "percent", FY2025_AR, ""),
    ("2023-12-31", "point_in_time", "occupancy_in_place_and_committed", 98.5, "percent", FY2025_AR, ""),
    ("2026-09-30", "point_in_time", "gla_retail_office_industrial", 35390, "thousands of sq ft", Q3_MDA, "Excludes residential and self-storage areas"),
    ("2025-12-31", "point_in_time", "gla_retail_office_industrial", 35585, "thousands of sq ft", Q3_MDA, ""),
    ("2024-12-31", "point_in_time", "gla_retail_office_industrial", 35300, "thousands of sq ft", FY2025_AR, ""),
    ("2023-12-31", "point_in_time", "gla_retail_office_industrial", 35045, "thousands of sq ft", FY2025_AR, ""),
    ("2026-09-30", "point_in_time", "nav_per_unit_diluted", 35.49, "CAD per unit", Q3_MDA, "Non-GAAP"),
    ("2025-12-31", "point_in_time", "nav_per_unit_diluted", 35.93, "CAD per unit", Q3_MDA, "Non-GAAP; matches 2025 annual report"),
    ("2025-09-30", "point_in_time", "nav_per_unit_diluted", 35.70, "CAD per unit", Q3_MDA, "Non-GAAP"),
    ("2024-12-31", "point_in_time", "nav_per_unit_diluted", 36.03, "CAD per unit", FY2025_AR, "Non-GAAP"),
    ("2023-12-31", "point_in_time", "nav_per_unit_diluted", 36.40, "CAD per unit", FY2025_AR, "Non-GAAP"),
    ("2026-09-30", "point_in_time", "debt_to_aggregate_assets", 45.1, "percent", Q3_MDA, "Non-GAAP; includes proportionate share of equity accounted investments"),
    ("2025-12-31", "point_in_time", "debt_to_aggregate_assets", 44.4, "percent", Q3_MDA, ""),
    ("2025-09-30", "point_in_time", "debt_to_aggregate_assets", 44.4, "percent", Q3_MDA, ""),
    ("2024-12-31", "point_in_time", "debt_to_aggregate_assets", 43.7, "percent", FY2025_AR, ""),
    ("2023-12-31", "point_in_time", "debt_to_aggregate_assets", 43.1, "percent", FY2025_AR, ""),
    ("2026-09-30", "point_in_time", "adjusted_debt_to_adjusted_ebitda", 9.9, "times", Q3_MDA, "Non-GAAP"),
    ("2025-12-31", "point_in_time", "adjusted_debt_to_adjusted_ebitda", 9.7, "times", Q3_MDA, ""),
    ("2024-12-31", "point_in_time", "adjusted_debt_to_adjusted_ebitda", 9.6, "times", FY2025_AR, ""),
    ("2023-12-31", "point_in_time", "adjusted_debt_to_adjusted_ebitda", 9.6, "times", FY2025_AR, ""),
    ("2026-09-30", "point_in_time", "investment_properties_gaap", 10896197, "CAD thousands", Q3_MDA, "GAAP"),
    ("2025-12-31", "point_in_time", "investment_properties_gaap", 10852939, "CAD thousands", Q3_MDA, "GAAP"),
    ("2026-09-30", "point_in_time", "weighted_average_interest_rate", 4.03, "percent", Q3_MDA, "Non-GAAP; includes proportionate share of equity accounted investments"),
    ("2025-12-31", "point_in_time", "weighted_average_interest_rate", 4.00, "percent", Q3_MDA, ""),
    # ----- Income / FFO / AFFO: year ended -----
    ("2025-12-31", "year", "ffo_total", 413838, "CAD thousands", FY2025_AR, "REALPAC White Paper (Jan 2022) basis; non-GAAP"),
    ("2024-12-31", "year", "ffo_total", 402556, "CAD thousands", FY2025_AR, "REALPAC White Paper (Jan 2022) basis; non-GAAP"),
    ("2025-12-31", "year", "ffo_per_unit_diluted", 2.27, "CAD per unit", FY2025_AR, "Diluted; basic was $2.32"),
    ("2024-12-31", "year", "ffo_per_unit_diluted", 2.23, "CAD per unit", FY2025_AR, "Diluted; basic was $2.26"),
    ("2025-12-31", "year", "affo_total", 369989, "CAD thousands", FY2025_AR, "REALPAC White Paper (Jan 2022) basis; non-GAAP"),
    ("2024-12-31", "year", "affo_total", 359396, "CAD thousands", FY2025_AR, ""),
    ("2025-12-31", "year", "affo_per_unit_diluted", 2.03, "CAD per unit", FY2025_AR, "Diluted; basic was $2.08"),
    ("2024-12-31", "year", "affo_per_unit_diluted", 1.99, "CAD per unit", FY2025_AR, "Diluted; basic was $2.02"),
    ("2025-12-31", "year", "affo_payout_ratio", 89.2, "percent", FY2025_AR, "Declared distributions divided by AFFO"),
    ("2024-12-31", "year", "affo_payout_ratio", 91.7, "percent", FY2025_AR, ""),
    # ----- Income / FFO / AFFO: Q3 and YTD -----
    ("2026-09-30", "three_months", "ffo_per_unit_diluted", 0.54, "CAD per unit", Q3_MDA, "Three months ended Sep 30, 2026; basic $0.55. Highlights also state FFO per Unit $0.54 vs $0.59 prior year."),
    ("2025-09-30", "three_months", "ffo_per_unit_diluted", 0.59, "CAD per unit", Q3_MDA, "Three months ended Sep 30, 2025; basic $0.60"),
    ("2026-09-30", "three_months", "ffo_with_adjustments_per_unit_diluted", 0.55, "CAD per unit", Q3_MDA, "Highlights: FFO with adjustments per Unit $0.55 vs $0.56 prior year"),
    ("2026-09-30", "nine_months", "ffo_per_unit_diluted", 1.66, "CAD per unit", Q3_MDA, "Nine months ended Sep 30, 2026; basic $1.70"),
    ("2025-09-30", "nine_months", "ffo_per_unit_diluted", 1.73, "CAD per unit", Q3_MDA, "Nine months ended Sep 30, 2025; basic $1.77"),
    ("2026-09-30", "three_months", "affo_per_unit_diluted", 0.47, "CAD per unit", Q3_MDA, "Three months ended Sep 30, 2026; basic $0.48"),
    ("2025-09-30", "three_months", "affo_per_unit_diluted", 0.48, "CAD per unit", Q3_MDA, "Three months ended Sep 30, 2025; basic $0.49"),
    ("2026-09-30", "nine_months", "affo_per_unit_diluted", 1.51, "CAD per unit", Q3_MDA, "Nine months ended Sep 30, 2026; basic $1.55"),
    ("2026-09-30", "three_months", "affo_payout_ratio", 96.8, "percent", Q3_MDA, "Declared distributions divided by AFFO"),
    ("2025-09-30", "three_months", "affo_payout_ratio", 95.1, "percent", Q3_MDA, ""),
    ("2026-09-30", "nine_months", "affo_payout_ratio", 89.7, "percent", Q3_MDA, ""),
    ("2025-09-30", "nine_months", "affo_payout_ratio", 87.4, "percent", Q3_MDA, ""),
    ("2026-09-30", "rolling_12_months", "affo_payout_ratio", 90.9, "percent", Q3_MDA_HIGHLIGHTS, "Stated in the Q3 highlights narrative: 'For the rolling 12 months, the payout ratio to AFFO was 90.9%'."),
    ("2026-09-30", "three_months", "same_property_noi_growth", 2.5, "percent", Q3_MDA, "SPNOI growth vs prior-year quarter; 3.8% excluding Anchors"),
    # ----- IR page / distributions (undated page, retrieved date applies) -----
    ("2026-11-28", "website_snapshot", "number_of_properties_ir_page", 201, "count", IR_PAGE, "KPI strip on the investors page; consistent with Sep 30, 2026 MD&A"),
    ("2026-11-28", "website_snapshot", "occupancy_ir_page", 98.2, "percent", IR_PAGE, "KPI strip; consistent with Sep 30, 2026 in-place and committed occupancy"),
    ("2026-11-28", "website_snapshot", "assets_headline_kpi_strip", 12.2, "CAD billions", IR_PAGE, "KPI strip says '$12.2 B In Assets'. The overview paragraph on the same page says '$12.1 Billion in assets'. Both wordings were retained; do not reconcile without a filing reference."),
    ("2026-11-28", "website_snapshot", "assets_headline_overview_paragraph", 12.1, "CAD billions", IR_PAGE, "Overview paragraph wording. See note on the $12.2 B KPI strip."),
    ("2026-11-28", "website_snapshot", "gla_ir_page", 35.4, "million sq ft", IR_PAGE, "KPI strip / overview ('35.4M SF')"),
    ("2026-11-28", "website_snapshot", "walmart_anchored_centres", 114, "count", IR_PAGE, "KPI strip"),
    ("2026-11-28", "website_snapshot", "acres_of_land", 3500, "acres", IR_PAGE, "KPI strip"),
    ("2026-11-01", "monthly_distribution", "distribution_per_unit", 0.15417, "CAD per unit", IR_PAGE, "November 2026 distribution; record date Nov 30, 2026; payable Dec 15, 2026. Same amount shown for Jan-Nov 2026 on the IR table. Annualized 12 x 0.15417 = $1.85004 per unit."),
]


def main() -> int:
    retrieved = now_ist_str()
    records = []
    for as_of, period_type, metric, value, unit, source, notes in ROWS:
        records.append(
            {
                "as_of_date": as_of,
                "period_type": period_type,
                "metric": metric,
                "value": value,
                "unit": unit,
                "source_document": source["source_document"],
                "source_url": source["source_url"],
                "source_location": source["source_location"],
                "document_date": source["document_date"],
                "retrieved_at_ist": retrieved,
                "notes": notes,
            }
        )
    df = pd.DataFrame(records)
    path = SC_DIR / "fundamentals_official.csv"
    df.to_csv(path, index=False)
    # A compact wide view of the core comparison metrics
    core = [
        "number_of_properties",
        "occupancy_in_place_and_committed",
        "nav_per_unit_diluted",
        "debt_to_aggregate_assets",
        "adjusted_debt_to_adjusted_ebitda",
        "ffo_per_unit_diluted",
        "affo_per_unit_diluted",
        "affo_payout_ratio",
    ]
    subset = df[df["metric"].isin(core) & df["period_type"].isin(["point_in_time", "year", "three_months", "nine_months", "rolling_12_months"])]
    wide_path = SC_DIR / "fundamentals_official_core.csv"
    subset.to_csv(wide_path, index=False)
    append_log(f"Wrote {len(df)} official SmartCentres fundamentals rows to {path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
