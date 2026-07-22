# Output columns explained

Every column across the pipeline's output files, in the order they're produced. The key that stitches all stages together is `domain` (called `company` in the two middle files).

## 1. competitors.csv, output of the competitor stage

| Column | What it is |
|---|---|
| `domain` | The target company (from your input list). |
| `market` | Its market (HK/SG/UK/AU), controls which country's Google is used. |
| `target_keyword` | The homepage title tag we read automatically, used as the search term to find rivals. |
| `competitors` | The real competitors you pasted, cleaned (self + Amazon/Wikipedia/directories stripped), comma-separated. |
| `competitor_count` | How many survived cleaning. |
| `status` | `ok` if 2+ competitors, else `skipped:too_few_competitors`. Only `ok` rows move on. |

## 2. aiv_gap.csv, output of the Semrush capture stage

| Column | What it is |
|---|---|
| `domain` | Target company. |
| `market` | Same as above. |
| `competitors` | Carried over from the competitor stage. |
| `missing_prompts` | The prompts you captured from Semrush's Missing report (where a competitor is named by AI and the target isn't), cleaned and joined with ` \| `. This is the hook payload. |
| `prompt_count` | How many prompts were captured. |
| `notes` | Optional free-text you can add per row. `nan` means empty. |
| `status` | `ok` if any prompt captured, else `skipped:no_gap` (target already shows everywhere). |

## 3. hook_data.csv, the merge, one clean row per domain

Where the four sources get assembled into the exact fields the email needs.

| Column | What it is | Source |
|---|---|---|
| `company` | Target domain. | competitors |
| `first_name` | Recipient name. Blank if no leads file, so emails say "Hey there". | leads file |
| `competitor_1`, `competitor_2` | First two competitors, split out. | competitors |
| `term_1`, `term_2` | First two Missing prompts, split out. `term_2` blank = single-prompt company. | aiv_gap |
| `target_as` | The target's authority score. | authority file (linkfarm) |
| `competitor_as` | The competitor's authority score. Blank until a per-competitor pull is added. | authority file |
| `spam_site_1`, `spam_site_2` | Farm/low-trust links pointing at the target. `spam_site_2` blank = only one farm. | authority file |
| `market` | Market. | competitors |

## 4. aiv_hooks.csv, output of the hook writer

Everything from hook_data.csv (same columns, same meaning) plus:

| Column | What it is |
|---|---|
| `hook_status` | `ok` if the email filled fully, `skipped:missing_core` if it lacked a required field (company/competitor/term), `unfilled` if a placeholder was left behind. |
| `authority_branch` | Which fallback fired: `spam` (named the spam sites), `as` (used the authority-score gap), or `none` (pure AI-visibility, no authority line). |
| `angle` | Which of the three templates was used. Rotates for variety. |
| `subject` | The generated subject line (first subject option of that angle). |
| `hook` | The full generated email body. |

## 5. example_domains_hooked.csv, the final deliverable

Your original input file, untouched, with the hook columns appended. So it's your original `domain` + `market`, then:

| Column | What it is |
|---|---|
| `aiv_subject` | The verified subject line for that company. |
| `aiv_hook` | The verified email body. This is what you map into your sequencer. |
| `aiv_angle` | Which template was used (handy for balancing angles). |
| `aiv_status` | `ok` = verified and shipped; `no_hook` = not captured; `verify_failed:*` = rendered but the claim didn't match its data, so held back. |

The `aiv_` prefix is deliberate: it guarantees these never collide with columns already in your export (the linkfarm files, for instance, already have their own `hook` column).
