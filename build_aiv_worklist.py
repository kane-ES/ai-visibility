"""
build_aiv_worklist.py - Semrush AI-visibility manual capture, pass 1 of 2.

Semrush's AI Visibility Toolkit has no API, so the "Missing" prompts are pulled
by hand. This builds a sheet that makes that as close to copy-paste as possible:
every row already has the target, its competitors, a one-click report link (if
the URL template is set in config), and the exact steps. The person with Semrush
access opens each link, copies the Missing prompts into one cell, done.

    python build_aiv_worklist.py --input output/competitors.csv

Input is the competitor stage output (domain, market, competitors, status). Only
rows that passed (status ok, 2+ competitors) get a capture row. Output:
worklists/aiv_worklist.csv. Fill the missing_prompts cell, then run
ingest_aiv_worklist.py. Separate multiple prompts with a new line or a | .
"""

import argparse
import os

import pandas as pd

import config
import common
import stages


def build(input_csv, out_csv):
    df = pd.read_csv(input_csv)
    if "status" in df.columns:
        dropped = len(df) - int((df["status"] == "ok").sum())
        df = df[df["status"] == "ok"].reset_index(drop=True)
        if dropped:
            print(f"\U0001f50e Skipped {dropped} rows that didn't pass the competitor stage")

    print(f"\U0001f4e5 {len(df)} domains to capture\n")

    rows = []
    for _, row in df.iterrows():
        domain = str(row.get("domain", "")).strip()
        market = str(row.get("market", "")).strip()
        comps = [c.strip() for c in str(row.get("competitors", "")).split(",") if c.strip()]
        rows.append({
            "domain": domain,
            "market": market,
            "competitors": ",".join(comps),
            "report_url": stages.aiv_report_url(domain, comps),
            "steps": config.AIV_CAPTURE_STEPS,
            "missing_prompts": "",   # <- paste here (one per line, or | separated)
            "notes": "",
        })
        print(f"  {domain} ... vs {', '.join(comps)}")

    cols = ["domain", "market", "competitors", "report_url", "steps",
            "missing_prompts", "notes"]
    common.write_output_csv([{k: r[k] for k in cols} for r in rows], out_csv)

    linked = "one-click links" if config.AIV_REPORT_URL_TEMPLATE else \
             "toolkit entry point (set AIV_REPORT_URL_TEMPLATE for one-click)"
    print(f"\n\U0001f4dd Worklist: {out_csv}")
    print(f"   Links: {linked}")
    print(f"   Open each report, paste the Missing prompts into missing_prompts, "
          f"then run ingest_aiv_worklist.py")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=os.path.join(config.OUTPUT_DIR, "competitors.csv"))
    ap.add_argument("--out", default=os.path.join(config.WORKLIST_DIR, "aiv_worklist.csv"))
    a = ap.parse_args()
    build(a.input, a.out)
