"""
usage.py - one place that counts what the pipeline spends.

Two meters, both off by default on today's build because nothing calls a paid
API yet:
  - Claude tokens: recorded automatically by common.claude_call on every request.
  - Semrush API units: call record_semrush(units) from the authority/AIV pull
    once that's wired to the Semrush API (the manual capture uses zero units).

Thread-safe so it works under the batch runner. Print the summary at the end of
a run with usage.report().
"""

import threading

import config

_lock = threading.Lock()
_claude = {}   # model -> {"calls", "in", "out", "cache_read", "cache_write"}
_semrush = {"calls": 0, "units": 0}


def record_claude(model, usage):
    """Add one Claude response's usage. `usage` is the API's usage dict."""
    if not usage:
        return
    with _lock:
        m = _claude.setdefault(model, {"calls": 0, "in": 0, "out": 0,
                                       "cache_read": 0, "cache_write": 0})
        m["calls"] += 1
        m["in"] += usage.get("input_tokens", 0) or 0
        m["out"] += usage.get("output_tokens", 0) or 0
        m["cache_read"] += usage.get("cache_read_input_tokens", 0) or 0
        m["cache_write"] += usage.get("cache_creation_input_tokens", 0) or 0


def record_semrush(units, calls=1):
    """Add Semrush API units consumed (per call cost depends on the endpoint)."""
    with _lock:
        _semrush["units"] += int(units or 0)
        _semrush["calls"] += calls


def _claude_cost(model, in_tok, out_tok, cache_read, cache_write):
    price_in, price_out = config.MODEL_PRICING.get(model, (0.0, 0.0))
    # cache reads ~0.1x input, cache writes ~1.25x input (Anthropic pricing)
    return (in_tok * price_in
            + cache_read * price_in * 0.1
            + cache_write * price_in * 1.25
            + out_tok * price_out) / 1_000_000


def totals():
    """Return a plain dict of everything counted, for programmatic use."""
    with _lock:
        claude_cost = sum(_claude_cost(m, d["in"], d["out"], d["cache_read"], d["cache_write"])
                          for m, d in _claude.items())
        semrush_cost = _semrush["units"] * config.SEMRUSH_USD_PER_UNIT
        return {
            "claude": {m: dict(d) for m, d in _claude.items()},
            "claude_usd": round(claude_cost, 4),
            "semrush_units": _semrush["units"],
            "semrush_calls": _semrush["calls"],
            "semrush_usd": round(semrush_cost, 4),
            "total_usd": round(claude_cost + semrush_cost, 4),
        }


def report():
    """Print the run's usage. Reads $0.00 when nothing hit a paid API."""
    t = totals()
    print("\n" + "─" * 50)
    print("USAGE THIS RUN")
    if t["claude"]:
        for m, d in t["claude"].items():
            print(f"  Claude {m}: {d['calls']} calls, "
                  f"{d['in']:,} in / {d['out']:,} out tokens")
    else:
        print("  Claude: 0 calls (hooks are template-filled, no LLM)")
    print(f"  Claude cost   : ${t['claude_usd']:.4f}")
    print(f"  Semrush units : {t['semrush_units']:,} ({t['semrush_calls']} calls)")
    print(f"  Semrush cost  : ${t['semrush_usd']:.4f}")
    print(f"  TOTAL         : ${t['total_usd']:.4f}")
    print("─" * 50)
    return t
