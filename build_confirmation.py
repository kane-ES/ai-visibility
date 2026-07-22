"""
build_confirmation.py - one consolidated review sheet, not a pile of CSVs.

The stage CSVs (competitors, aiv_gap, hook_data, aiv_hooks) are pipeline
plumbing. This collapses them into a single spreadsheet, one row per company,
every relevant field beside its hook, so a human can confirm each email against
the data that produced it before anything is sent.

Output is .xlsx (opens directly in Google Sheets and Excel) with a frozen header
and a wrapped hook column.

    python build_confirmation.py

Reads output/aiv_hooks.csv (plus output/competitors.csv for the search keyword).
Writes output/confirmation.xlsx.
"""

import argparse
import os

import pandas as pd

import config


def _join(row, *keys):
    vals = [str(row.get(k, "")).strip() for k in keys]
    return ", ".join(v for v in vals if v and v.lower() != "nan")


def build(hooks_csv, competitors_csv, out_xlsx):
    h = pd.read_csv(hooks_csv)

    # bring in the search keyword from the competitor stage, if available
    kw = {}
    if os.path.exists(competitors_csv):
        c = pd.read_csv(competitors_csv)
        if "target_keyword" in c.columns:
            kw = dict(zip(c["domain"].astype(str), c["target_keyword"].astype(str)))

    rows = []
    for _, r in h.iterrows():
        rows.append({
            "domain": r.get("company", ""),
            "market": r.get("market", ""),
            "search keyword": kw.get(str(r.get("company", "")), ""),
            "competitors": _join(r, "competitor_1", "competitor_2"),
            "AI prompts (gap)": str(r.get("term_1", "") or "") +
                                (f" | {r.get('term_2')}" if str(r.get("term_2", "")).strip()
                                 and str(r.get("term_2", "")).lower() != "nan" else ""),
            "target authority": r.get("target_as", ""),
            "competitor authority": r.get("competitor_as", ""),
            "spam links": _join(r, "spam_site_1", "spam_site_2"),
            "angle": r.get("angle", ""),
            "authority angle": r.get("authority_branch", ""),
            "subject": r.get("subject", ""),
            "hook": r.get("hook", ""),
            "status": r.get("hook_status", ""),
        })
    df = pd.DataFrame(rows)

    os.makedirs(os.path.dirname(os.path.abspath(out_xlsx)), exist_ok=True)
    with pd.ExcelWriter(out_xlsx, engine="openpyxl") as xw:
        df.to_excel(xw, index=False, sheet_name="confirmation")
        ws = xw.sheets["confirmation"]
        ws.freeze_panes = "A2"
        widths = {"domain": 22, "market": 8, "search keyword": 30, "competitors": 28,
                  "AI prompts (gap)": 40, "target authority": 14, "competitor authority": 16,
                  "spam links": 22, "angle": 10, "authority angle": 14,
                  "subject": 40, "hook": 90, "status": 12}
        from openpyxl.utils import get_column_letter
        from openpyxl.styles import Alignment, Font
        for i, col in enumerate(df.columns, start=1):
            ws.column_dimensions[get_column_letter(i)].width = widths.get(col, 16)
            ws.cell(row=1, column=i).font = Font(bold=True)
        hook_col = list(df.columns).index("hook") + 1
        for row in range(2, len(df) + 2):
            ws.cell(row=row, column=hook_col).alignment = Alignment(wrap_text=True, vertical="top")

    print(f"\U0001f4be confirmation sheet -> {out_xlsx}")
    print(f"   {len(df)} companies, {int((df['status'] == 'ok').sum())} with a ready hook")
    print("   opens in Google Sheets (File > Open) or Excel")
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--hooks", default=os.path.join(config.OUTPUT_DIR, "aiv_hooks.csv"))
    ap.add_argument("--competitors", default=os.path.join(config.OUTPUT_DIR, "competitors.csv"))
    ap.add_argument("--out", default=os.path.join(config.OUTPUT_DIR, "confirmation.xlsx"))
    a = ap.parse_args()
    build(a.hooks, a.competitors, a.out)
