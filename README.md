# AI-Visibility Hook Pipeline

Take a domain export CSV, find each target's real competitors, pull AI-visibility
gap data from Semrush, and write one combined outreach hook per domain. Standalone
pipeline, reuses linkfarm's structure and conventions. See `PLAN.md` for the full spec.

## Setup

```bash
cp .env.example .env      # then fill in your keys (see below)
pip install -r requirements.txt
```

Keys are read from `.env` (gitignored, never committed):
- `ANTHROPIC_API_KEY` — only if hook writing is switched to LLM generation (today the hooks are template-filled, so it's optional).
- `SEMRUSH_API_KEY` — only for the automated authority pull; the AI-visibility capture is manual and needs no key.
- `SERP_API_KEY` — only if you wire a paid SERP provider for the competitor step.

None are required to run the current template-based flow. See `RUNBOOK.md` for the full run.

## Status

Whole pipeline built and tested. The only manual steps are the two captures that
need Semrush access (competitor Google search, AI-visibility Missing prompts).

## Layout

| File | Role |
|---|---|
| `config.py` | Single source of truth: **the one model string**, keys, thresholds, markets, and the two gate flags. Nothing tunable is hardcoded in a stage. |
| `common.py` | Shared infra: `claude_call` (fail-closed), `strip_em_dashes`, `run_batch` (checkpoint/resume), CSV IO, domain helpers. |
| `aiv_pipeline.py` | Orchestrator skeleton: row schema, gate enforcement, stage stubs. |
| `stages.py` | Real stage-2 logic (homepage title -> target keyword), shared. |
| `build_competitor_worklist.py` | Manual SERP mode, pass 1: auto keyword + a worklist a person Googles from. |
| `ingest_competitor_worklist.py` | Manual SERP mode, pass 2: clean the pasted competitors, enforce min 2. |
| `build_aiv_worklist.py` | Semrush AIV capture, pass 1: one-click report links + paste cells. |
| `ingest_aiv_worklist.py` | Semrush AIV capture, pass 2: clean the pasted Missing prompts. |
| `build_hook_data.py` | Merge: assemble hook_data.csv from competitors + AIV + authority + leads. |
| `build_hooks.py` | Stage 5: fill the email angles with pulled data + authority ladder. |
| `templates/*.txt` | The three email angles. Editable copy, decoupled from code. |
| `finalize_hooks.py` | Stage 6: verify each hook, write it back onto the original export intact. |
| `input/` | Domain export CSVs (domain in column A). |
| `output/` | Hook output CSVs (originals kept intact). |
| `worklists/` | Path B: per-domain capture worklists. |
| `screenshots/` | Path B: local fallback for manual captures. |

## Hard constraints (from the linkfarm audit)

- **One model string**, in `config.MODEL`. Never hardcode a model in a stage.
- **Fail closed.** `common.claude_call` returns `ok=False` on any error; callers
  skip the domain. This is the deliberate change from linkfarm, whose ICP check
  failed open. Never silently pass an unvetted domain.
- **No em dashes** in generated copy. `common.strip_em_dashes` runs on every hook
  at output.
- Verify hooks against real rendered Semrush data, not the model's narrative.

## The two gates (both behind a config flag, default to the safe branch)

**Gate 1 — Semrush access** (`AIV_SEMRUSH_MODE`)
- `api` — Path A. Business/Advanced plan, pull AIV data programmatically.
- `worklist` — **default, safe.** No API. Emit a per-domain capture worklist,
  human captures in the browser, a second script ingests it back.

**Gate 2 — SERP source** (`AIV_SERP_MODE`)
- `api` — a SERP provider is wired up (needs `SERP_API_KEY` + `AIV_SERP_PROVIDER`).
- `none` — **default, safe.** No source. The pipeline stops at competitor ID and
  flags it. We do not scrape Google at scale.

## Run the scaffold check

```powershell
python aiv_pipeline.py --check --input input/domains.csv --market HK
```

Validates config, both gates, and that the input CSV parses. `--run` refuses
until the stages behind the active gates are implemented.

## Next build steps

3. Stages 2 + 3 (keyword + competitor ID). Test on ~5 domains, eyeball competitors.
4. Stage 4, both paths behind the Gate 1 flag.
5. Stage 5, hook composition (linkfarm angle + AI-visibility multiplier).
6. Segment run end to end, verify against live Semrush, then scale.
