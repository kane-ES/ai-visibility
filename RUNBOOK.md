# Runbook, start to finish

Every command in order. PowerShell, Windows. Run everything from the project folder:

```powershell
cd "C:\Users\aldri\Documents\ai visibility"
```

Manual steps are called out. Everything else is automated. Test on 5 domains first.

---

## 0. Prepare the input

Put your domain list in `input\` as a CSV with a `domain` column and a `market` column (HK / SG / UK / AU). Example: `input\domains.csv`.

```
domain,market
headspin.io,UK
biz2credit.com,UK
```

---

## 1. Build the competitor worklist (auto)

```powershell
python build_competitor_worklist.py --input input\domains.csv --market UK
```

Reads each homepage, works out the search term, writes `worklists\competitor_worklist.csv`.

## 2. Find competitors (MANUAL)

Open `worklists\competitor_worklist.csv`. For each row:
- click the link in `google_search`
- paste the real competitor domains into `competitor_1` ... `competitor_5` (skip directories, Amazon, Wikipedia, the company itself)
- save the file (keep it as CSV, same name)

## 3. Ingest competitors (auto)

```powershell
python ingest_competitor_worklist.py
```

Cleans them, keeps only companies with 2+ real competitors. Writes `output\competitors.csv`.

---

## 4. Build the Semrush worklist (auto)

```powershell
python build_aiv_worklist.py
```

Writes `worklists\aiv_worklist.csv`, one row per company with a report link and the steps.

## 5. Capture the AI-visibility gap (MANUAL, needs Semrush)

Open `worklists\aiv_worklist.csv`. For each row:
- click `report_url`, get to Competitor Research > Topics & Prompts, filter to **Missing**
- copy the prompt column, paste into `missing_prompts` (one per line or separated by `|`)
- if the Missing report is empty, leave it blank (that company has no gap)
- save the file

## 6. Ingest the gap (auto)

```powershell
python ingest_aiv_worklist.py
```

Cleans and de-dupes the prompts, caps at 8. Writes `output\aiv_gap.csv`.

---

## 7. Merge everything (auto)

```powershell
python build_hook_data.py --authority "..\linkfarm\hooked\link_farm_hooks_fintechrevo.csv"
```

Joins competitors + prompts + authority score + spam links into `output\hook_data.csv`.
Point `--authority` at whichever linkfarm CSV has these domains' authority scores and farms.
Add `--leads path\to\leads.csv` (a `domain,first_name` file) to fill first names instead of "there".

## 8. Write the hooks (auto)

```powershell
python build_hooks.py
```

Fills the three email angles from the data. Writes `output\aiv_hooks.csv`.

## 9. Verify and write back to your list (auto)

```powershell
python finalize_hooks.py --original input\domains.csv
```

Verifies each hook against its data, appends the hook columns to your original list.
Writes `output\domains_hooked.csv` (named after your input). Original file untouched.

## 10. Build the confirmation sheet (auto)

```powershell
python build_confirmation.py
```

One consolidated spreadsheet, every field beside its hook, for review before sending.
Writes `output\confirmation.xlsx` (opens in Google Sheets).

---

## The whole run at a glance

```powershell
python build_competitor_worklist.py --input input\domains.csv --market UK
#   MANUAL: fill competitors in worklists\competitor_worklist.csv
python ingest_competitor_worklist.py

python build_aiv_worklist.py
#   MANUAL: capture Missing prompts in worklists\aiv_worklist.csv
python ingest_aiv_worklist.py

python build_hook_data.py --authority "..\linkfarm\hooked\link_farm_hooks_fintechrevo.csv"
python build_hooks.py
python finalize_hooks.py --original input\domains.csv
python build_confirmation.py
```

Deliverable: `output\confirmation.xlsx` to review, `output\domains_hooked.csv` to load into the sequencer (map the `aiv_hook` column).

---

## Notes

- **Test on 5 first.** Run the whole thing on 5 domains, eyeball the confirmation sheet, then scale.
- **Resumable.** If an ingest step is interrupted, re-run the same command.
- **Semrush key is IP-whitelisted.** Run from your normal machine, not a cloud box.
- **Only steps 2 and 5 are manual.** Both are copy-paste from a pre-built sheet.
