"""
aiv_pipeline.py - orchestrator skeleton for the AI-visibility hook pipeline.

This is the scaffold (PLAN.md build order step 2). It wires the flow, the row
schema, the two gates, checkpointing, and fail-closed error handling. The five
per-domain stages are stubs here on purpose: they get filled in by later build
steps (stages 2-3, then 4, then 5). Everything around them is done.

Run the scaffold check without implementing a single stage:

    python aiv_pipeline.py --check --input input/domains.csv --market HK

That validates config, the two gates, and that the input CSV parses. A full run
(--run) will refuse until the stages behind the active gates are implemented.
"""

import argparse
import sys

import config
import common


# ── ROW SCHEMA ───────────────────────────────────────────────────────────────
def blank_result(domain, market):
    """The output row. Original export columns are preserved by the caller;
    these are the columns this pipeline adds."""
    return {
        "domain": domain,
        "market": market,
        "target_keyword": "",     # stage 2
        "competitors": "",        # stage 3 (comma-joined hosts)
        "competitor_count": 0,    # stage 3
        "aiv_missing_prompts": "",  # stage 4 (the hook payload)
        "aiv_source": "",         # "api" | "worklist" | ""
        "hook": "",               # stage 5, em dashes stripped
        "status": "",             # ok | skipped:<reason>
        "skip_reason": "",
    }


# ── STAGES (stubs — filled in by later build steps) ──────────────────────────
def extract_target_keyword(domain, market):
    """PLAN stage 2: fetch homepage, title tag -> primary target keyword."""
    raise NotImplementedError("stage 2 (keyword extraction) - build step 3")


def identify_competitors(domain, keyword, market):
    """PLAN stage 3: run keyword through country SERP, take top 2-5 organic,
    filter directories/aggregators/self. Gated by SERP_MODE (Gate 2)."""
    raise NotImplementedError("stage 3 (competitor ID) - build step 3")


def pull_aiv_gap(domain, competitors, market):
    """PLAN stage 4: AIV Competitor Research > Topics & Prompts > Missing.
    Path A (api) pulls it; Path B (worklist) emits a capture task. Gate 1."""
    raise NotImplementedError("stage 4 (AI visibility pull) - build step 4")


def compose_hook(domain, keyword, competitors, aiv_missing):
    """PLAN stage 5: combine linkfarm angle + AI-visibility angle into one hook.
    Must run output through common.strip_em_dashes()."""
    raise NotImplementedError("stage 5 (hook composition) - build step 5")


# ── PER-DOMAIN DRIVER ────────────────────────────────────────────────────────
def process_row(i, total, row, batch_market=None):
    domain = str(row.get("domain", "")).strip()
    market = common.resolve_market(row, batch_market)
    result = blank_result(domain, market)

    if not domain:
        result["status"] = "skipped:no_domain"
        result["skip_reason"] = "no_domain"
        return result, f"[{i}/{total}] (empty) ... ❌ no domain"

    # Fail-closed skeleton. Each stage either returns data or the row is skipped
    # with a reason. No stage failure ever falls through as a pass.
    try:
        keyword = extract_target_keyword(domain, market)
        result["target_keyword"] = keyword

        competitors = identify_competitors(domain, keyword, market)
        result["competitors"] = ",".join(competitors)
        result["competitor_count"] = len(competitors)
        if len(competitors) < config.COMPETITORS_MIN:
            result["status"] = "skipped:too_few_competitors"
            result["skip_reason"] = "too_few_competitors"
            return result, f"[{i}/{total}] {domain} ... ❌ <{config.COMPETITORS_MIN} competitors"

        aiv = pull_aiv_gap(domain, competitors, market)
        result["aiv_missing_prompts"] = aiv.get("missing", "")
        result["aiv_source"] = aiv.get("source", "")

        hook = compose_hook(domain, keyword, competitors, result["aiv_missing_prompts"])
        result["hook"] = common.strip_em_dashes(hook)
        result["status"] = "ok"
        return result, f"[{i}/{total}] {domain} ... ✅"

    except NotImplementedError as e:
        result["status"] = "skipped:not_implemented"
        result["skip_reason"] = str(e)
        return result, f"[{i}/{total}] {domain} ... ⏸  {e}"
    except Exception as e:
        # Fail closed: any unexpected error skips the domain, never passes it.
        result["status"] = "skipped:error"
        result["skip_reason"] = str(e)[:120]
        return result, f"[{i}/{total}] {domain} ... ❌ {str(e)[:80]}"


# ── GATES ────────────────────────────────────────────────────────────────────
def check_gates():
    """Report the two PLAN gates. Returns (ok_to_run, messages)."""
    msgs, ok = [], True

    # Gate 1: Semrush access
    if config.SEMRUSH_MODE == "api":
        msgs.append("Gate 1 (Semrush): Path A - API mode.")
    elif config.SEMRUSH_MODE == "worklist":
        msgs.append("Gate 1 (Semrush): Path B - worklist mode (default, safe).")
    else:
        ok = False
        msgs.append(f"Gate 1 (Semrush): INVALID mode '{config.SEMRUSH_MODE}' (use api|worklist).")

    # Gate 2: SERP source
    if config.SERP_MODE == "api":
        if not config.SERP_API_KEY or not config.SERP_PROVIDER:
            ok = False
            msgs.append("Gate 2 (SERP): api mode but SERP_API_KEY/SERP_PROVIDER not set.")
        else:
            msgs.append(f"Gate 2 (SERP): API via {config.SERP_PROVIDER}.")
    elif config.SERP_MODE == "none":
        ok = False
        msgs.append("Gate 2 (SERP): no source wired up (default). Pipeline stops at "
                    "competitor ID. Set AIV_SERP_MODE=api once a provider exists.")
    else:
        ok = False
        msgs.append(f"Gate 2 (SERP): INVALID mode '{config.SERP_MODE}' (use api|none).")

    return ok, msgs


# ── ENTRY ────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description="AI-visibility hook pipeline")
    ap.add_argument("--input", help="input domain CSV (domain in column A)")
    ap.add_argument("--output", default=f"{config.OUTPUT_DIR}/aiv_hooks.csv")
    ap.add_argument("--market", default=None, help="batch market: HK|SG|UK|AU")
    ap.add_argument("--check", action="store_true", help="validate scaffold + gates, no run")
    ap.add_argument("--run", action="store_true", help="run the full pipeline")
    args = ap.parse_args()

    print("\U0001f527 AI-visibility hook pipeline")
    print(f"   model        : {config.MODEL}")
    print(f"   semrush mode : {config.SEMRUSH_MODE}")
    print(f"   serp mode    : {config.SERP_MODE}")
    print(f"   market       : {args.market or config.DEFAULT_MARKET} (default if per-row absent)\n")

    gates_ok, msgs = check_gates()
    for m in msgs:
        print("   " + m)
    print()

    if args.market and args.market.upper() not in config.VALID_MARKETS:
        print(f"❌ market '{args.market}' not in {config.VALID_MARKETS}")
        sys.exit(2)

    if not args.input:
        print("No --input given. Scaffold and gates reported above.")
        return

    df = common.read_input_csv(args.input)
    print(f"\U0001f4e5 Loaded {len(df)} domains from {args.input}")

    if args.check or not args.run:
        print("✅ Scaffold check complete. Add --run once stages/gates are ready.")
        return

    if not gates_ok:
        print("⛔ Gates not satisfied (see above). Refusing to run.")
        sys.exit(1)

    common.run_batch(
        df,
        lambda i, total, row: process_row(i, total, row, batch_market=args.market),
        args.output,
    )


if __name__ == "__main__":
    main()
