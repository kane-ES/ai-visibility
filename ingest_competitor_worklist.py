"""
ingest_competitor_worklist.py - manual SERP mode, pass 2 of 2.

Reads the filled-in worklist, cleans the competitors a person pasted in, and
writes the competitor list the AI-visibility stage will use.

    python ingest_competitor_worklist.py --worklist worklists/competitor_worklist.csv

Cleaning: normalize to bare hosts, drop the target itself and junk hosts
(Amazon, Wikipedia, directories - config.SERP_EXCLUDE_HOSTS), de-dupe, cap at
COMPETITORS_MAX. Fail-closed: any domain with fewer than COMPETITORS_MIN real
competitors is marked skipped, never passed downstream.
"""

import argparse
import os

import pandas as pd

import config
import common

COMPETITOR_COLS = [f"competitor_{i}" for i in range(1, config.COMPETITORS_MAX + 1)]


def clean_competitors(domain, raw_values):
    self_host = common.host_of(domain)
    seen, kept = set(), []
    for v in raw_values:
        v = str(v).strip()
        if not v or v.lower() == "nan":
            continue
        host = common.host_of(v)
        if not host or host == self_host:
            continue
        # match excluded hosts and any of their subdomains (en.wikipedia.org)
        if any(host == ex or host.endswith("." + ex) for ex in config.SERP_EXCLUDE_HOSTS):
            continue
        if host in seen:
            continue
        seen.add(host)
        kept.append(host)
    return kept[:config.COMPETITORS_MAX]


def ingest(worklist_csv, out_csv):
    df = pd.read_csv(worklist_csv)
    present = [c for c in COMPETITOR_COLS if c in df.columns]
    rows = []
    ok = 0
    for _, row in df.iterrows():
        domain = str(row.get("domain", "")).strip()
        market = str(row.get("market", "")).strip()
        comps = clean_competitors(domain, [row.get(c, "") for c in present])
        rec = {"domain": domain, "market": market,
               "target_keyword": row.get("target_keyword", ""),
               "competitors": ",".join(comps), "competitor_count": len(comps)}
        if len(comps) >= config.COMPETITORS_MIN:
            rec["status"] = "ok"
            ok += 1
            print(f"  {domain} ... ✅ {len(comps)} competitors: {', '.join(comps)}")
        else:
            rec["status"] = "skipped:too_few_competitors"
            print(f"  {domain} ... ❌ only {len(comps)} (need {config.COMPETITORS_MIN})")
        rows.append(rec)

    common.write_output_csv(rows, out_csv)
    print(f"\n\U0001f4be {ok}/{len(rows)} domains have enough competitors -> {out_csv}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--worklist", default=os.path.join(config.WORKLIST_DIR, "competitor_worklist.csv"))
    ap.add_argument("--out", default=os.path.join(config.OUTPUT_DIR, "competitors.csv"))
    a = ap.parse_args()
    ingest(a.worklist, a.out)
