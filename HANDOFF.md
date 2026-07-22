# HANDOFF — AI-Visibility Hook Pipeline

Context dump for the next chat. Read this first.

## What this is

A standalone pipeline in `C:\Users\aldri\Documents\ai visibility`. It takes a domain export CSV, finds each domain's real competitors, captures the AI-visibility gap from Semrush (the prompts where AI names competitors but not the target), and writes one combined outreach hook per domain. Reuses linkfarm's conventions. Kane (kane@ethicalseo.io) owns it and relays output into a Slack channel with a CEO, a technical colleague Ralf, and Konstantin.

## Current state: DONE, end to end, on GitHub

- **Whole pipeline is built and tested.** Runs from domain list to a finished hook column on the original CSV.
- **On GitHub, PRIVATE:** https://github.com/kane-ES/ai-visibility (`master`, initial commit `7c2ff4b`). Pushed via `gh` CLI (account kane-ES).
- **Local git repo** in the project dir. `.env` holds the real keys, gitignored, not in the repo or history.
- **Full docs in the repo:** README, PLAN, FLOW, COLUMNS, RUNBOOK, FAQ, REPORT (+ this HANDOFF, local only).

## Load-bearing decisions (not derivable from code)

- **Semrush AI Visibility Toolkit has NO API** (confirmed with Semrush support, 2026-07). The "Missing" report is UI-only, so that data is captured **by hand** from the Semrush account. Kane has the access and does the capture.
- **Company pays ~1k EUR/mo on Semrush and will NOT add another tool.** API-capable alternatives (Ahrefs Brand Radar ~$828/mo, Otterly ~$189/mo, Peec ~$95/mo) are off the table. Don't re-propose them.
- **SERP/competitor step is manual for now** (no paid SERP API), automatable later behind a flag.
- **Hooks are template-filled, deterministic — NOT LLM-generated.** The pipeline makes **zero Claude API calls and zero Semrush API calls at runtime** today (authority comes from a linkfarm CSV, AIV is manual). Running it costs ~$0. `usage.py` counts tokens/units + cost, reads $0 now, starts showing real numbers only if LLM hook-gen or the Semrush authority pull is turned on.

## File map

| File | Role |
|---|---|
| `config.py` | Single source of truth: the one MODEL string, keys (from `.env`), thresholds, markets, gate flags, pricing. Loads `.env` itself (no dependency). |
| `common.py` | Shared: fail-closed `claude_call`, `strip_em_dashes`, `run_batch`, CSV IO, domain helpers. |
| `usage.py` | Token/unit + cost counter, wired into `claude_call`; `record_semrush()` ready for the authority pull. |
| `stages.py` | Stage 2 keyword extraction (homepage title) + AIV report-URL helper. |
| `build_competitor_worklist.py` / `ingest_competitor_worklist.py` | Manual SERP pass: build a Google-search sheet, ingest + clean pasted competitors (min 2, drop Amazon/Wikipedia/self/subdomains). |
| `build_aiv_worklist.py` / `ingest_aiv_worklist.py` | Manual Semrush pass: build a capture sheet (report links), ingest pasted Missing prompts (dedupe, cap 8). |
| `build_hook_data.py` | Merge competitors + AIV + authority (linkfarm CSV) + leads into one row per domain. |
| `build_hooks.py` | Fill the 3 email angles from `templates/*.txt` via the authority ladder (spam links -> AS gap -> pure AI gap). |
| `finalize_hooks.py` | Verify each hook contains its captured data, append `aiv_*` columns to the original export intact. |
| `build_confirmation.py` | One consolidated review .xlsx (opens in Google Sheets), every field beside its hook. |
| `aiv_pipeline.py` | Orchestrator skeleton (stage stubs); real work runs through the scripts above. |
| `templates/angle_1..3.txt` | The 3 email angles. Editable copy, decoupled from code. |

## How to run (from `RUNBOOK.md`)

```
python build_competitor_worklist.py --input input/domains.csv --market UK
#   MANUAL: run the Google searches, paste competitors, save
python ingest_competitor_worklist.py
python build_aiv_worklist.py
#   MANUAL: open each Semrush Missing report, paste the prompts, save
python ingest_aiv_worklist.py
python build_hook_data.py --authority "../linkfarm/hooked/link_farm_hooks_fintechrevo.csv"
python build_hooks.py
python finalize_hooks.py --original input/domains.csv
python build_confirmation.py
```

Only the two capture steps are manual (need Semrush access). Test on 5 domains first; ingests are resumable; run from Kane's machine (Semrush key is IP-whitelisted).

## Template / format notes (from Ralf's feedback, partly open)

- `output/testing2.xlsx` / `output/testing.xlsx` are Kane's **target layout**: `domain, main keyword, competitors (full URLs), AI prompts (gap) (ChatGPT), (Google AI Overview), (Gemini), AI prompts (gap), target authority, competitor authority, spam links, angle, authority angle, subject, hook, status`. No `market` column.
- The 3 `templates/angle_*.txt` files were edited (tighter, brand-name-oriented copy) after the initial build — that's the current copy, keep it.
- Ralf's asks NOT yet fully applied: remove `market` column; split AI prompts into per-platform columns (ChatGPT/AIO/Gemini); brand names not raw domains in hooks; output all 3 angles per company; rewrite hooks (partly done via the template edits). The template rebuild + per-platform columns + Semrush-export ingest are not built yet.
- Real Semrush Missing report has an **Export button** — an export-file ingest would replace copy-paste. Grab the browser URL once to set `AIV_REPORT_URL_TEMPLATE` for one-click links.

## What's left / next

1. **A real batch** (Kane's move): do the two captures on real domains, see real hooks. Actual validation. All tests so far used real domains/authority/spam but STAND-IN competitors and prompts.
2. **Hardening (~17h, named tasks):** AUTH-1 competitor authority pull (Semrush Backlinks API, fills `competitor_as`), NET-1 retries, RESUME-1 resume+logs, INPUT-1 input hardening, QA-1 copy QA gate, RUN-1 orchestrator+runbook. SEC-1 (secrets to env) is DONE.
3. **Template rework** per Ralf: per-platform prompt columns, all-3-angles-per-company, brand-name lookup, Semrush-export ingest, prompt-type filter (keep buyer-intent prompts, drop target's-own-brand terms).
4. **Rotate the Anthropic + Semrush keys** (plaintext before the scrub; nothing's in the repo, just hygiene).
5. **Add Konstantin** as a repo collaborator if he still wants access (need his GitHub username).

## How Kane wants updates

Short, precise, paste-ready for Slack. Single-asterisk `*bold*`, no headers/tables when he asks for "a Slack reply". **No em dashes anywhere.** Avoid AI-tells. He dislikes being asked questions — pre-answer options rather than firing questions. Keep it technical even for non-technical readers.

## Test data

Linkfarm hook CSVs in `Documents\linkfarm\hooked` (fintechrevo = 22 rows, smallest) carry real domains, `authority_score`, and farm/spam sites — usable as the `--authority` source. Canonical linkfarm source: `Documents\outreach tools\linkfarm-main\linkfarm-main`.
