# The full flow, step by step

What happens to a company from raw list to finished hook. Each step lists what goes in, what the pipeline does, when it drops a company, and what comes out. "Auto" means the script does it, "manual" means a person does it.

## The short version

Prospect list -> find what they do -> find their competitors -> find the AI prompts where competitors win and they don't -> pull their authority/spam data -> write one email -> verify it -> write it back to the list.

A company can drop out at several points. If it does, it's logged with a reason and never ships a half-built email. Nothing is invented; every claim in an email traces to captured data.

---

## Step 0. Prospect list (input)
- **In:** the domain export from the linkfarm pipeline (companies already flagged as having farm/low-trust backlinks, already quality-filtered on Semrush Authority Score 10 to 60, live, English, real mid-market B2B/SaaS).
- **Out:** a CSV of domains, each with a market (HK/SG/UK/AU).
- These are the prospects. Same list feeds both the link-farm angle and the AI-visibility angle.

## Step 1. Read the homepage (auto)
- **In:** each domain.
- **Does:** fetches the homepage, reads the title tag to work out what the company does.
- **Drops:** if the site is dead or blocks us, it's logged and skipped.
- **Out:** a search keyword per company.

## Step 2. Find competitors (manual search, auto everything else)
- **In:** the search keyword + market.
- **Does:** the keyword is run as a Google search in the company's country. A person runs the searches from a pre-built sheet (automatable later with a paid SERP API). The organic results ranking alongside the target are its real competitors.
- **Cleans:** strips directories, marketplaces (Amazon), Wikipedia, and the company itself. Subdomains of those too.
- **Drops:** fewer than 2 real competitors, skip.
- **Out:** 2 to 5 competitors per company.
- **Why not Semrush's auto-competitor tool:** it returned non-competitors, so live search rankings are used instead.

## Step 3. Find the AI-visibility gap (manual capture, auto everything else)
- **In:** the target + its competitors.
- **Does:** in Semrush's AI Visibility Toolkit, the "Missing" report lists the prompts where a competitor is cited by AI (ChatGPT, Perplexity, Gemini, AI Overviews) and the target is not. Semrush has no API for this, so a person captures it from a pre-built worklist (the report link is per company; they copy the prompts).
- **Does not:** generate keywords. The prompts come straight from Semrush. A planned filter keeps category and competitor-alternative prompts and drops the target's own brand terms.
- **Drops:** no gap captured (target already shows everywhere), skip.
- **Out:** up to 8 "Missing" prompts per company. This is the hook payload.

## Step 4. Pull authority and spam data (auto)
- **In:** the target (and its competitors).
- **Does:** reads the Authority Score and the farm/low-trust backlink domains, from the linkfarm data or a Semrush Backlinks call.
- **Out:** target authority score, competitor authority score, and any spam/farm links.

## Step 5. Merge (auto)
- **Does:** joins competitors + prompts + authority + (optional) lead names into one clean row per company.
- **Out:** one data row per company with every field the email needs.

## Step 6. Write the hook (auto)
- **Does:** fills one of three email angles with the data. The "why you're losing" line follows a fallback ladder:
  1. real farm/spam links -> name them
  2. else an authority-score gap -> "you're at 28 vs their 54"
  3. else nothing -> lean on the pure AI-visibility gap
- The three angles rotate for variety. Em dashes are stripped.
- **Drops:** missing a required field (company, a competitor, a prompt), skip.
- **Out:** a subject line and email body per company.

## Step 7. Verify and write back (auto)
- **Does:** checks each email actually contains the competitor, prompt, and spam site it claims (the copy is filled from data, so the claim must trace to the data). Anything that fails is held back, not sent.
- **Out:** the original list, untouched, with the verified subject and hook added as new columns. Plus a single confirmation sheet (one row per company, every field beside its hook) for a human to review before sending.

---

## Where each piece of data comes from

| Field | Source |
|---|---|
| Prospect domains | linkfarm pipeline (Ahrefs farm exports, qualified) |
| Search keyword | the company's homepage title tag |
| Competitors | live Google search, filtered |
| AI prompts (the gap) | Semrush AI Visibility "Missing" report (manual capture) |
| Authority scores + spam links | Semrush Authority Score / Backlinks (or linkfarm data) |
| First names | your send list |

## Two manual steps, everything else automated
1. Running the Google searches for competitors.
2. Capturing the Semrush "Missing" prompts.
Both need Semrush access and are done from pre-built sheets, so the human part is copy-paste, not navigation. Both automate later if a SERP API and (someday) an AIV API are adopted.
