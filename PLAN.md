# PLAN.md, updated workflow

Competitor + AI-visibility hook pipeline. This version reflects the decisions made after checking what Semrush actually offers. Supersedes the original plan on the two open gates.

## Purpose

Take the domain export CSV, find each target's real competitors, pull the AI-visibility gap from Semrush, and write one combined outreach hook per domain. Standalone pipeline, reuses linkfarm's structure and conventions. Test on a small segment first, then scale.

## Hard constraints (unchanged)

- Model string centralized in one config, never hardcoded per-script.
- Qualify/generation steps fail closed. On any error, log and skip the domain. Never pass an unvetted domain.
- No em dashes in generated hook copy (stripped on output).
- Verify hooks against real captured Semrush data, not the model's narrative.

## Resolved decisions (the two gates)

### Gate 1, Semrush access: RESOLVED, manual capture only

Semrush's AI Visibility Toolkit has no API. The "Missing" report is UI-only. The company already pays ~1k euro/month for Semrush and will not add another tool, so the paid API alternatives (Ahrefs Brand Radar, Otterly, Peec) are off the table.

Decision: capture the AI-visibility data by hand from the Semrush account we already have. The person with Semrush access (Kane) does the capture. The pipeline automates everything around it and pre-builds the sheet so the manual part is copy-paste, not navigation.

The `api` path stays in the code behind the config flag, unused, in case a source with an API is adopted later. Default is `worklist` (manual).

### Gate 2, SERP source: manual for now, automatable later

No paid SERP API is connected, and we do not scrape Google at scale. The homepage read is automated; the Google searches are run by hand from a generated worklist. If a paid SERP provider (DataForSEO, SerpAPI, Semrush SERP) is added later, flip the flag and this step goes fully automatic with no other change. Default is `manual`.

## Stages and who does what

| Stage | What happens | Auto or manual |
|---|---|---|
| 1. Ingest | Read domain CSV, domain in column A, market per row (HK/SG/UK/AU, AU for the AI KYB Agent campaign) | auto |
| 2. Keyword | Fetch homepage, take the title tag as the target keyword | auto |
| 3. Competitor ID | Run the keyword through a country Google search, take top 2 to 5 organic, drop directories/marketplaces/self, need 2+ | manual search (worklist), rest auto |
| 4. AI-visibility pull | Semrush Competitor Research > Topics & Prompts > Missing. Capture the prompts where a competitor is named by AI and the target isn't (top 8) | manual capture (worklist), rest auto |
| 5. Hook | Combine the AI-visibility angle (named prompts + rivals) with the link-farm angle. Em dashes stripped | auto |
| 6. Output | Hook written to a new column, original export kept intact. Skipped rows carry a reason | auto |

Fail-closed applies at every checkpoint: no keyword, fewer than 2 competitors, no gap captured, or a failed hook call all skip the domain with a logged reason rather than shipping something unverified.

## The manual load (what Kane actually does)

Two copy-paste passes, each on its own worklist, each resumable and testable on 5 first.

Competitor pass:
1. Tool builds a sheet with each company's Google search pre-filled.
2. Run each search, paste the competitor domains into the row.
3. Tool cleans them (drops Amazon, Wikipedia, self, subdomains of those), enforces 2+.

AI-visibility pass:
1. Tool builds a sheet with a report link, competitors, and steps per company.
2. Open each Missing report, copy the prompt column, paste into the row. Empty report means no gap, leave it blank.
3. Tool cleans and de-dupes the prompts, caps at 8, marks no-gap rows skipped.

One setup step makes the AIV links near one-click: open the first real Missing report, copy the browser URL, and it goes into `AIV_REPORT_URL_TEMPLATE` so every row deep-links to the filtered report for that company.

## Build status

Done and tested on real sites:
- Scaffold: `config.py` (one model string, keys, flags), `common.py` (fail-closed Claude wrapper, em-dash strip, batch runner, CSV IO), `aiv_pipeline.py` orchestrator.
- Stage 2 keyword extraction (`stages.py`).
- Stage 3 competitor pass: `build_competitor_worklist.py`, `ingest_competitor_worklist.py`.
- Stage 4 AI-visibility pass: `build_aiv_worklist.py`, `ingest_aiv_worklist.py`.
- Stage 5 hook composition: `build_hooks.py` + editable `templates/*.txt`. Tested at
  400 domains, 100% filled, 0 stray placeholders, 0 em dashes, authority fallback
  ladder (spam links -> AS gap -> pure AI gap) working. Copy is decoupled from code.

- Merge step `build_hook_data.py`: assembles `hook_data.csv` from competitors + AIV +
  authority (linkfarm CSV or Semrush) + leads, keyed on domain. Tested end to end on the
  real fintechrevo file: pulled real authority scores and the real fintechrevo.com spam
  link, joined captures, rendered finished emails. Correctly skipped rows missing a
  captured gap.

- Stage 6 verify + write-back: `finalize_hooks.py`. Verifies each hook actually contains
  its captured competitor, term, and spam site (deterministic fill, so the claim must
  trace to the data), then appends namespaced `aiv_*` columns to the original export
  without touching a single original column. Tested on the real fintechrevo file: 22 rows
  kept intact, hooks written for the captured domains, no column collisions.

The whole pipeline is now built. The only remaining inputs are the two manual captures
that need Semrush access (competitor Google step, AIV Missing prompts) and, optionally:
- a per-competitor authority pull to fill `competitor_as` for the AS-gap line
- a leads file for real first names instead of the "there" fallback

## Run order (current)

```
python build_competitor_worklist.py --input input/domains.csv --market HK
#   run the searches, paste competitors
python ingest_competitor_worklist.py            # -> output/competitors.csv

python build_aiv_worklist.py                    # -> worklists/aiv_worklist.csv
#   open each Missing report, paste the prompts
python ingest_aiv_worklist.py                   # -> output/aiv_gap.csv

# next: hook writer (stage 5) -> output/aiv_hooks.csv
```

## Next steps

1. Build the hook writer (stage 5) so real hooks come out of a test capture.
2. Add the verify step and final output (stage 6).
3. Run a 5-company segment end to end, eyeball the hooks, then scale.
