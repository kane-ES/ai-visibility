"""
build_competitor_worklist.py - manual SERP mode, pass 1 of 2.

Automated part: reads each company's homepage and works out the search term.
Manual part: writes a worklist a person opens, runs each Google search by hand,
and pastes the competitor domains into the blank columns.

    python build_competitor_worklist.py --input input/domains.csv --market HK

Output: worklists/competitor_worklist.csv

Fill competitor_1..competitor_5 with the real businesses ranking for that search
(skip Amazon, Wikipedia, directories, and the company itself). Leave blanks
where there aren't five. Then run ingest_competitor_worklist.py.
"""

import argparse
import os

import config
import common
import stages

COMPETITOR_COLS = [f"competitor_{i}" for i in range(1, config.COMPETITORS_MAX + 1)]


def build(input_csv, market, out_csv):
    df = common.read_input_csv(input_csv)
    print(f"\U0001f4e5 Loaded {len(df)} domains from {input_csv}\n")

    rows = []
    for _, row in df.iterrows():
        domain = row["domain"]
        mkt = common.resolve_market(row, market)
        kw = stages.extract_target_keyword(domain)

        rec = {"domain": domain, "market": mkt,
               "target_keyword": kw["keyword"], "raw_title": kw["raw_title"]}
        if kw["ok"]:
            rec["google_search"] = stages.google_search_url(kw["keyword"], mkt)
            rec["status"] = "ready"
            print(f"  {domain} ... ✅ '{kw['keyword']}'")
        else:
            rec["google_search"] = ""
            rec["status"] = f"skip: {kw['reason']}"   # fail-closed, human sees why
            print(f"  {domain} ... ❌ {kw['reason']}")
        for c in COMPETITOR_COLS:
            rec[c] = ""
        rows.append(rec)

    cols = (["domain", "market", "target_keyword", "raw_title",
             "google_search", "status"] + COMPETITOR_COLS)
    common.write_output_csv([{k: r.get(k, "") for k in cols} for r in rows], out_csv)

    ready = sum(1 for r in rows if r["status"] == "ready")
    print(f"\n\U0001f4dd Worklist: {out_csv}")
    print(f"   {ready}/{len(rows)} ready to search. Fill the competitor columns, "
          f"then run ingest_competitor_worklist.py")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--market", default=None, help="HK|SG|UK|AU (per-row overrides)")
    ap.add_argument("--out", default=os.path.join(config.WORKLIST_DIR, "competitor_worklist.csv"))
    a = ap.parse_args()
    build(a.input, a.market, a.out)
