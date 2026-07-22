"""
config.py - single source of truth for the AI-visibility hook pipeline.

Everything tunable lives here. Stage scripts import from this module and never
hardcode a model string, key, or threshold of their own. This is a hard
constraint carried from the linkfarm audit: one model string, one place.

Secrets are read from the environment only (see the KEYS section). Copy
.env.example to .env and fill it in; this module loads that .env automatically.
No key is ever hardcoded here, so this file is safe to publish.
"""

import os
import sys

# Windows consoles default to cp1252 and crash on the emoji in our log lines.
# Force UTF-8 output everywhere this pipeline runs; never let a log char kill a run.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _load_dotenv():
    """Minimal .env loader (no dependency). Reads KEY=VALUE lines from a .env
    file next to this module into os.environ without overwriting real env vars."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                os.environ.setdefault(k, v)
    except Exception:
        pass


_load_dotenv()

# ── MODEL ────────────────────────────────────────────────────────────────────
# The ONE model string for the whole pipeline. Never hardcode a model in a
# stage script. If a stage needs a different tier, add it here, not there.
MODEL = "claude-haiku-4-5-20251001"

# ── USAGE PRICING (for the token/unit counter) ───────────────────────────────
# USD per 1M tokens (input, output). Used only to price the usage report; it
# does not change what runs. Update if Anthropic pricing changes.
MODEL_PRICING = {
    "claude-haiku-4-5-20251001": (1.00, 5.00),
    "claude-haiku-4-5":          (1.00, 5.00),
    "claude-sonnet-5":           (3.00, 15.00),
    "claude-opus-4-8":           (5.00, 25.00),
}
# Semrush bills API *units*, not tokens. ~$50 per 1M units (varies by plan).
SEMRUSH_USD_PER_UNIT = 50.0 / 1_000_000

# ── KEYS ─────────────────────────────────────────────────────────────────────
# Loaded from the environment. NEVER hardcode a key here; this file is public.
# Copy .env.example to .env, fill in the values, and load it (the pipeline reads
# a .env file automatically via _load_dotenv below). Missing keys only matter
# for the stages that actually call that API, so they're allowed to be empty.
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
SEMRUSH_API_KEY   = os.environ.get("SEMRUSH_API_KEY", "")
# SERP provider key (DataForSEO / SerpAPI / etc). Empty by default -> Gate 2
# stays on the safe branch. See SERP_MODE below.
SERP_API_KEY = os.environ.get("SERP_API_KEY", "")

# ── GATE 1: Semrush access (PLAN.md) ─────────────────────────────────────────
# CONFIRMED 2026-07: Semrush's AI Visibility Toolkit has NO API. The "Missing"
# report is UI-only, so "worklist" is not just the safe default, it's the only
# real path for that data on our current subscription. "api" is kept for the day
# a source with an API is used instead (Ahrefs Brand Radar / Otterly / Peec),
# but the company is staying on the Semrush plan it already pays for.
# "api"      -> pull AIV data programmatically (no supported source today).
# "worklist" -> (DEFAULT) emit a per-domain worklist, capture by hand, ingest back.
SEMRUSH_MODE = os.environ.get("AIV_SEMRUSH_MODE", "worklist")

# ── GATE 2: SERP source (PLAN.md) ────────────────────────────────────────────
# "api"    -> a SERP provider is wired up (needs SERP_API_KEY + SERP_PROVIDER).
# "manual" -> (DEFAULT) no paid API yet. The homepage read is still automated;
#             a person runs the Google searches by hand from a generated
#             worklist, then we ingest the results back. Good for a test batch.
# "none"   -> hard stop. No source at all; pipeline refuses at competitor ID.
SERP_MODE = os.environ.get("AIV_SERP_MODE", "manual")
SERP_PROVIDER = os.environ.get("AIV_SERP_PROVIDER", "")  # "dataforseo" | "serpapi" | "semrush"

# ── MARKETS ──────────────────────────────────────────────────────────────────
# Market is a per-row or per-batch input, never hardcoded per script.
# AU is reserved for the AI KYB Agent campaign (PLAN.md, stage 1).
VALID_MARKETS = ("HK", "SG", "UK", "AU")
DEFAULT_MARKET = "HK"

# Google country/host params per market, for the SERP stage (Path A of Gate 2).
MARKET_SERP = {
    "HK": {"gl": "hk", "hl": "en", "google_domain": "google.com.hk"},
    "SG": {"gl": "sg", "hl": "en", "google_domain": "google.com.sg"},
    "UK": {"gl": "uk", "hl": "en", "google_domain": "google.co.uk"},
    "AU": {"gl": "au", "hl": "en", "google_domain": "google.com.au"},
}

# ── AI VISIBILITY (stage 4, manual capture) ──────────────────────────────────
# The AIV Toolkit has no API, so the capture is a person opening one report per
# domain and pasting the "Missing" prompts back. This template turns each row
# into a one-click deep link so that person (the one with Semrush access) barely
# has to navigate. Grab the real URL from the account ONCE: open Competitor
# Research > Topics & Prompts, set the "Missing" filter, copy the browser URL,
# and paste it here with {domain} where the target sits (and {competitors} if the
# URL encodes them). Until it's set, rows carry the base entry point + written
# steps, which still works, just with a couple more clicks per row.
AIV_TOOLKIT_URL = "https://www.semrush.com/ai-visibility/"
AIV_REPORT_URL_TEMPLATE = os.environ.get("AIV_REPORT_URL_TEMPLATE", "")
# Short reminder written into every worklist row so the capture never needs docs.
AIV_CAPTURE_STEPS = ("Competitor Research > Topics & Prompts > filter to "
                     "\"Missing\". Copy the prompts where a competitor shows "
                     "but this domain doesn't.")
MISSING_PROMPTS_MAX = 8   # cap prompts kept per domain so hooks stay focused

# ── COMPETITOR ID (stage 3) ──────────────────────────────────────────────────
COMPETITORS_MIN = 2   # below this, the domain is skipped (not enough signal)
COMPETITORS_MAX = 5   # take at most this many real competitors
# Hosts filtered out of SERP results before picking competitors.
SERP_EXCLUDE_HOSTS = {
    "google.com", "youtube.com", "facebook.com", "linkedin.com", "twitter.com",
    "x.com", "instagram.com", "reddit.com", "wikipedia.org", "amazon.com",
    "yelp.com", "trustpilot.com", "g2.com", "capterra.com", "clutch.co",
    "crunchbase.com", "glassdoor.com", "indeed.com", "medium.com",
}

# ── HTTP / RUNTIME ───────────────────────────────────────────────────────────
REQUEST_TIMEOUT  = 15
THREADS          = 8
DELAY_BETWEEN    = 0.3
CHECKPOINT_EVERY = 100
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

# ── PATHS ────────────────────────────────────────────────────────────────────
BASE_DIR        = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR       = os.path.join(BASE_DIR, "input")
OUTPUT_DIR      = os.path.join(BASE_DIR, "output")
WORKLIST_DIR    = os.path.join(BASE_DIR, "worklists")     # Path B: capture worklists
SCREENSHOT_DIR  = os.path.join(BASE_DIR, "screenshots")   # Path B: local fallback for captures

for _d in (INPUT_DIR, OUTPUT_DIR, WORKLIST_DIR, SCREENSHOT_DIR):
    os.makedirs(_d, exist_ok=True)
