"""
finalize_hooks.py - stage 6: verify each hook, then write it back to the
original export as new columns, leaving every original column untouched.

Verify (PLAN.md: check against the real captured data, not a model's narrative):
our hooks are filled deterministically from the captured competitors, prompts,
and authority, so verifying means confirming the specific claims in the email
actually trace to that data. For each shippable hook we assert that its
competitor, its term, and (on the spam branch) its named spam site all appear in
the body. Anything that fails is held back, not sent.

    python finalize_hooks.py --original input/domains.csv --hooks output/aiv_hooks.csv

Output: output/<original>_hooked.csv. The original file is never modified. Rows
with no hook keep all their original data and get a blank hook plus a reason.
"""

import argparse
import os

import pandas as pd

import config
import common

# Namespaced so they never collide with columns already in the export (the
# linkfarm CSVs, for instance, already have their own `hook`/`hook_status`).
NEW_COLS = ["aiv_subject", "aiv_hook", "aiv_angle", "aiv_status"]


def verify(row):
    """Return (ok, reason). The email must actually contain what it claims."""
    if row.get("hook_status") != "ok":
        return False, str(row.get("hook_status", "no_hook"))
    body = f"{row.get('subject','')} {row.get('hook','')}".lower()
    for field in ("competitor_1", "term_1"):
        val = str(row.get(field, "")).strip().lower()
        if not val or val == "nan" or val not in body:
            return False, f"verify_failed:{field}_not_in_body"
    if row.get("authority_branch") == "spam":
        s1 = str(row.get("spam_site_1", "")).strip().lower()
        if s1 and s1 not in body:
            return False, "verify_failed:spam_site_not_in_body"
    return True, "ok"


def finalize(original_csv, hooks_csv, out_csv):
    orig = pd.read_csv(original_csv)
    orig_key = "domain" if "domain" in orig.columns else orig.columns[0]
    orig["_k"] = orig[orig_key].astype(str).str.strip()

    hooks = pd.read_csv(hooks_csv)
    hooks["_k"] = hooks["company"].astype(str).str.strip()

    # verify each hook row
    by_key = {}
    verified = held = 0
    for _, r in hooks.iterrows():
        ok, reason = verify(r)
        if ok:
            verified += 1
        elif r.get("hook_status") == "ok":
            held += 1   # rendered but failed verification
        by_key[r["_k"]] = {
            "aiv_subject": r.get("subject", "") if ok else "",
            "aiv_hook": r.get("hook", "") if ok else "",
            "aiv_angle": r.get("angle", "") if ok else "",
            "aiv_status": "ok" if ok else reason,
        }

    def attach(k):
        return by_key.get(k, {"aiv_subject": "", "aiv_hook": "", "aiv_angle": "",
                              "aiv_status": "no_hook"})

    # guard against a name that somehow already exists in the export
    safe = {c: (c if c not in orig.columns else c + "_2") for c in NEW_COLS}
    for col in NEW_COLS:
        orig[safe[col]] = orig["_k"].map(lambda k, c=col: attach(k)[c])
    orig = orig.drop(columns=["_k"])
    status_col = safe["aiv_status"]

    os.makedirs(os.path.dirname(os.path.abspath(out_csv)), exist_ok=True)
    orig.to_csv(out_csv, index=False)

    shipped = int((orig[status_col] == "ok").sum())
    print(f"\U0001f4be {len(orig)} original rows kept intact -> {out_csv}")
    print(f"   hooks written & verified : {shipped}")
    print(f"   held back (failed verify): {held}")
    print(f"   no hook (not captured)   : {len(orig) - shipped - held}")
    return orig


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--original", required=True)
    ap.add_argument("--hooks", default=os.path.join(config.OUTPUT_DIR, "aiv_hooks.csv"))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    out = a.out or os.path.join(
        config.OUTPUT_DIR,
        os.path.splitext(os.path.basename(a.original))[0] + "_hooked.csv")
    finalize(a.original, a.hooks, out)
