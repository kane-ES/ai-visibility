"""
build_hooks.py - stage 5: fill the email angles with the pulled data.

Copy lives in templates/*.txt so it can be rewritten without touching this file.
Data lives in the input CSV. This renders one email per domain by merging them.

The authority line follows the fallback ladder we agreed on, per domain:
  1. real farm/low-trust links  -> name [spam_site_1] and [spam_site_2]
  2. else an authority-score gap -> "you're at 28 vs their 54"
  3. else nothing               -> drop the line, lean on the pure AI gap
Angle 3 leans on domain trust, so it's only used when 1 or 2 apply. Angles 1
and 2 read fine with no authority line, so they cover the branch-3 domains.

Fail-closed: if any placeholder is left unfilled after render, the row is
flagged hook_status=unfilled rather than shipping a broken email.

    python build_hooks.py --input output/hook_data.csv --output output/aiv_hooks.csv

Expected input columns (missing ones are treated as blank):
  company, first_name, competitor_1, competitor_2, term_1, term_2,
  target_as, competitor_as, spam_site_1, spam_site_2, market
"""

import argparse
import os
import re

import pandas as pd

import config
import common
import usage

TEMPLATE_DIR = os.path.join(config.BASE_DIR, "templates")
_LEFTOVER = re.compile(r"[\[{][^\]}\n]*[\]}]")   # any [placeholder] or {token} not filled
_BLANKS = re.compile(r"\n[ \t]*\n[ \t]*(?:\n[ \t]*)+")  # 3+ newlines -> one blank line


def load_templates():
    """Load each angle file into {name: (subject_lines, body)}."""
    out = {}
    for fn in sorted(os.listdir(TEMPLATE_DIR)):
        if not fn.endswith(".txt"):
            continue
        raw = open(os.path.join(TEMPLATE_DIR, fn), encoding="utf-8").read()
        subs_block, body = raw.split("---BODY---", 1)
        subs = [s.strip() for s in subs_block.replace("SUBJECTS", "", 1).splitlines() if s.strip()]
        out[fn[:-4]] = (subs, body.strip())
    return out


def _v(row, key):
    val = row.get(key, "")
    if val is None:
        return ""
    s = str(val).strip()
    if s.lower() == "nan":
        return ""
    # pandas reads integer columns with blanks as floats: "28.0" -> "28"
    if re.fullmatch(r"-?\d+\.0+", s):
        s = s.split(".")[0]
    return s


def authority_sentence(vals):
    """The swappable culprit line. Returns (sentence, branch)."""
    if vals["spam_site_1"]:
        if vals["spam_site_2"]:
            links = (f"a trail of low-trust and farm links (like {vals['spam_site_1']} "
                     f"and {vals['spam_site_2']})")
        else:
            links = f"a low-trust link footprint from sites like {vals['spam_site_1']}"
        return (f"Part of the problem is domain authority: {vals['company']} has {links} "
                f"that weaken the trust signals AI models use when picking which brands to "
                f"recommend."), "spam"
    if vals["target_as"] and vals["competitor_as"]:
        return (f"Part of the problem is domain authority: {vals['company']} sits at an "
                f"authority score of {vals['target_as']} versus {vals['competitor_1']}'s "
                f"{vals['competitor_as']}, the kind of signal AI models lean on when picking "
                f"which brands to recommend."), "as"
    return "", "none"


def render_row(row, index, templates):
    vals = {k: _v(row, k) for k in (
        "company", "first_name", "competitor_1", "competitor_2",
        "term_1", "term_2", "target_as", "competitor_as",
        "spam_site_1", "spam_site_2")}
    vals["first_name"] = vals["first_name"] or "there"

    # hard requirements for any angle
    if not (vals["company"] and vals["competitor_1"] and vals["term_1"]):
        return {"hook_status": "skipped:missing_core", "authority_branch": "",
                "angle": "", "subject": "", "hook": ""}

    vals["terms_phrase"] = (f'"{vals["term_1"]}" or "{vals["term_2"]}"'
                            if vals["term_2"] else f'"{vals["term_1"]}"')
    if not vals["competitor_2"]:
        vals["competitor_2"] = vals["competitor_1"]
    sentence, branch = authority_sentence(vals)
    vals["authority_sentence"] = sentence

    # angle 3 needs an authority line; skip it when there isn't one
    pool = ["angle_1", "angle_2", "angle_3"] if branch != "none" else ["angle_1", "angle_2"]
    angle = pool[index % len(pool)]
    subs, body = templates[angle]

    def fill(text):
        for k, v in vals.items():
            text = text.replace("{" + k + "}", v)
        return text

    subject = common.strip_em_dashes(fill(subs[0]))
    hook = common.strip_em_dashes(fill(body))
    hook = _BLANKS.sub("\n\n", hook).strip()

    leftover = _LEFTOVER.search(subject) or _LEFTOVER.search(hook)
    status = "unfilled" if leftover else "ok"
    return {"hook_status": status, "authority_branch": branch, "angle": angle,
            "subject": subject, "hook": hook}


def build(input_csv, output_csv):
    templates = load_templates()
    df = pd.read_csv(input_csv)
    records = []
    for i, row in df.iterrows():
        r = row.to_dict()
        r.update(render_row(row, i, templates))
        records.append(r)
    common.write_output_csv(records, output_csv)

    out = pd.DataFrame(records)
    print(f"\n\U0001f4be {len(out)} rows -> {output_csv}")
    print(out["hook_status"].value_counts().to_string())
    if "authority_branch" in out:
        print("\nauthority branch used:")
        print(out[out["hook_status"] == "ok"]["authority_branch"].value_counts().to_string())
    return records


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=os.path.join(config.OUTPUT_DIR, "hook_data.csv"))
    ap.add_argument("--output", default=os.path.join(config.OUTPUT_DIR, "aiv_hooks.csv"))
    a = ap.parse_args()
    build(a.input, a.output)
    usage.report()
