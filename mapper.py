"""
VANGUARDDD mapper — Vanguard Duration Data
Frequency : Daily (business days)

Scraped data format (from scraper.fetch_data):
  {
    "date": "YYYY-MM-DD",
    "vcit": float,   # Average Duration — Intermediate-Term Corporate Bond ETF
    "vcsh": float,   # Average Duration — Short-Term Corporate Bond ETF
    "vclt": float,   # Average Duration — Long-Term Corporate Bond ETF
  }

Output format (AfricaAI 2-header-row):
  Row 0 : codes        [None, "VANGUARDDD.INTERMEDIATE...", "VANGUARDDD.SHORTTERM...", "VANGUARDDD.LONGTERM..."]
  Row 1 : descriptions [None, "Vanguard Intermediate-Term...", "Vanguard Short-Term...", "Vanguard Long-Term..."]
  Row 2+: data         ["YYYY-MM-DD", vcit_float, vcsh_float, vclt_float]  ascending by date
"""

import os
import pandas as pd

COLUMN_HEADERS = {
    "codes": [
        None,
        "VANGUARDDD.INTERMEDIATETERMCORPORATEBONDETF.AVGDURATION.B",
        "VANGUARDDD.SHORTTERMCORPORATEBONDETF.AVGDURATION.B",
        "VANGUARDDD.LONGTERMCORPORATEBONDETF.AVGDURATION.B",
    ],
    "descriptions": [
        None,
        "Vanguard Intermediate-Term Corporate Bond ETF",
        "Vanguard Short-Term Corporate Bond ETF",
        "Vanguard Long-Term Corporate Bond ETF",
    ],
}


def map_to_output(scraped: dict, existing_path: str = None) -> pd.DataFrame:
    """
    Build the full output DataFrame by appending the scraped row to existing data.

    scraped       : {"date": "YYYY-MM-DD", "vcit": float, "vcsh": float, "vclt": float}
    existing_path : path to the most recent DATA xlsx (optional)

    Returns AfricaAI 2-header-row DataFrame.
    """
    existing_rows = []

    if existing_path and os.path.exists(existing_path):
        ex = pd.read_excel(existing_path, header=None)
        for i in range(2, len(ex)):
            row = ex.iloc[i]
            d = str(row[0]).strip()
            if d in ("nan", "None", ""):
                continue
            vals = []
            for c in range(1, 4):
                raw = str(row[c]).strip()
                try:
                    vals.append(float(raw) if raw not in ("nan", "None", "") else None)
                except (ValueError, TypeError):
                    vals.append(None)
            existing_rows.append([d] + vals)
        print(f"[mapper] Loaded {len(existing_rows)} existing rows from {os.path.basename(existing_path)}")

    # Append scraped row if date not already present
    dates_present = {r[0] for r in existing_rows}
    if scraped["date"] not in dates_present:
        existing_rows.append([scraped["date"], scraped["vcit"], scraped["vcsh"], scraped["vclt"]])
        print(f"[mapper] Appended new row: {scraped['date']}")
    else:
        print(f"[mapper] Date {scraped['date']} already present — no row added")

    existing_rows.sort(key=lambda r: r[0])

    output_rows = [COLUMN_HEADERS["codes"], COLUMN_HEADERS["descriptions"]] + existing_rows
    return pd.DataFrame(output_rows)


def build_metadata_rows() -> list[dict]:
    """Return metadata rows for the META xlsx file."""
    codes = COLUMN_HEADERS["codes"][1:]
    descs = COLUMN_HEADERS["descriptions"][1:]
    meta = []
    for code, desc in zip(codes, descs):
        meta.append(
            {
                "CODE": code,
                "DESCRIPTION": desc,
                "DATASET": "VANGUARDDD",
                "SOURCE": "Vanguard Personal Investors",
                "FREQUENCY": "Daily",
                "UNIT": "Years",
                "NEXT_RELEASE_DATE": "",
            }
        )
    return meta
