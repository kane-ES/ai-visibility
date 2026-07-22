"""
ingest_aiv_worklist.py - Semrush AI-visibility manual capture, pass 2 of 2.

Reads the filled worklist, cleans the Missing prompts that were pasted in, and
writes the gap data the hook stage will use.

    python ingest_aiv_worklist.py --worklist worklists/aiv_worklist.csv

Prompts may be separated by new lines, |, or ;. Cleaning: trim, collapse
whitespace, de-dupe case-insensitively, cap at MISSING_PROMPTS_MAX. A row left
blank means "no gap found" (the target already shows everywhere the competitors
do) and is marked skipped:no_gap, so it never produces a hook with nothing to
say. Output: output/aiv_gap.csv.
"""

import argparse
import os
import re

import pandas as pd

import config
import common

_SPLIT = re.compile(r"[\n|;]+")
_WS = re.compile(r"\s+")


def clean_prompts(raw):
    if not isinstance(raw, str):
        return []
    seen, kept = set(), []
    for p in _SPLIT.split(raw):
        p = _WS.sub(" ", p).strip().strip("-•*").strip()
        if not p:
            continue
        key = p.lower()
        if key in seen:
            continue
        seen.add(key)
        kept.append(p)
    return kept[:config.MISSING_PROMPTS_MAX]


def ingest(worklist_csv, out_csv):
    df = pd.read_csv(worklist_csv)
    rows, ok = [], 0
    for _, row in df.iterrows():
        domain = str(row.get("domain", "")).strip()
        prompts = clean_prompts(row.get("missing_prompts", ""))
        rec = {
            "domain": domain,
            "market": str(row.get("market", "")).strip(),
            "competitors": str(row.get("competitors", "")).strip(),
            "missing_prompts": " | ".join(prompts),
            "prompt_count": len(prompts),
            "notes": str(row.get("notes", "")).strip(),
        }
        if prompts:
            rec["status"] = "ok"
            ok += 1
            print(f"  {domain} ... ✅ {len(prompts)} missing prompts")
        else:
            rec["status"] = "skipped:no_gap"
            print(f"  {domain} ... — no gap captured")
        rows.append(rec)

    common.write_output_csv(rows, out_csv)
    print(f"\n\U0001f4be {ok}/{len(rows)} domains have a gap to pitch -> {out_csv}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--worklist", default=os.path.join(config.WORKLIST_DIR, "aiv_worklist.csv"))
    ap.add_argument("--out", default=os.path.join(config.OUTPUT_DIR, "aiv_gap.csv"))
    a = ap.parse_args()
    ingest(a.worklist, a.out)
