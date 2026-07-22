"""
build_hook_data.py - assemble hook_data.csv from the pieces, keyed on domain.

Merges the four sources so you never hand-map columns again:
  --competitors  output/competitors.csv   competitor stage (required)
  --aiv          output/aiv_gap.csv        Semrush Missing prompts (terms)
  --authority    <csv>                     authority score + farm/spam links
  --leads        <csv>                     first names for the send list

Only --competitors is required; the rest are optional and merged when present.
The authority file just needs a `domain` column plus any of `authority_score`
and `farms` (the linkfarm hooks/qualified CSVs already have both, so point it
straight at one). Leads needs `domain` + `first_name`.

Output: output/hook_data.csv, ready for build_hooks.py. This step only
assembles; build_hooks is the single gate that decides what's shippable.

    python build_hook_data.py --authority ../linkfarm/hooked/link_farm_hooks_fintechrevo.csv
"""

import argparse
import os

import pandas as pd

import config


def _split(val, sep):
    return [x.strip() for x in str(val).split(sep) if x.strip() and str(x).lower() != "nan"]


def _load(path, cols):
    """Read a CSV keyed on domain, keep only wanted cols that exist."""
    if not path or not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    if "domain" not in df.columns:
        df = df.rename(columns={df.columns[0]: "domain"})
    df["domain"] = df["domain"].astype(str).str.strip()
    keep = ["domain"] + [c for c in cols if c in df.columns]
    return df[keep].drop_duplicates(subset="domain")


def build(competitors_csv, aiv_csv, authority_csv, leads_csv, out_csv):
    comp = _load(competitors_csv, ["market", "competitors", "status"])
    if comp is None:
        raise SystemExit(f"competitors file not found: {competitors_csv}")
    # only domains that passed the competitor stage
    if "status" in comp.columns:
        comp = comp[comp["status"] == "ok"]

    aiv = _load(aiv_csv, ["missing_prompts"])
    auth = _load(authority_csv, ["authority_score", "farms"])
    leads = _load(leads_csv, ["first_name"])

    df = comp
    for other in (aiv, auth, leads):
        if other is not None:
            df = df.merge(other, on="domain", how="left")

    rows = []
    for _, r in df.iterrows():
        comps = _split(r.get("competitors", ""), ",")
        terms = _split(r.get("missing_prompts", ""), "|")
        farms = _split(r.get("farms", ""), ",")
        rows.append({
            "company": r["domain"],
            "first_name": str(r.get("first_name", "")).strip().replace("nan", ""),
            "competitor_1": comps[0] if comps else "",
            "competitor_2": comps[1] if len(comps) > 1 else "",
            "term_1": terms[0] if terms else "",
            "term_2": terms[1] if len(terms) > 1 else "",
            "target_as": r.get("authority_score", ""),
            "competitor_as": "",   # filled when a per-competitor authority pull is added
            "spam_site_1": farms[0] if farms else "",
            "spam_site_2": farms[1] if len(farms) > 1 else "",
            "market": str(r.get("market", "")).strip(),
        })

    out = pd.DataFrame(rows)
    os.makedirs(os.path.dirname(os.path.abspath(out_csv)), exist_ok=True)
    out.to_csv(out_csv, index=False)

    have_terms = int((out["term_1"] != "").sum())
    have_auth = int((out["target_as"].astype(str).str.strip().replace("nan", "") != "").sum())
    have_spam = int((out["spam_site_1"] != "").sum())
    print(f"\U0001f4be {len(out)} domains -> {out_csv}")
    print(f"   with AIV terms   : {have_terms}")
    print(f"   with authority   : {have_auth}")
    print(f"   with spam links  : {have_spam}")
    print("   next: python build_hooks.py")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--competitors", default=os.path.join(config.OUTPUT_DIR, "competitors.csv"))
    ap.add_argument("--aiv", default=os.path.join(config.OUTPUT_DIR, "aiv_gap.csv"))
    ap.add_argument("--authority", default="")
    ap.add_argument("--leads", default="")
    ap.add_argument("--out", default=os.path.join(config.OUTPUT_DIR, "hook_data.csv"))
    a = ap.parse_args()
    build(a.competitors, a.aiv, a.authority, a.leads, a.out)
