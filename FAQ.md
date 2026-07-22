# AI Visibility Pipeline, common questions

Notes on how the thing works and why it's built the way it is. Skim the headers, the answers are short.

## What it does

**What is this, in one line?**
It takes a list of company websites and, for each one, finds where AI tools recommend their competitors instead of them, then writes a personalized cold-email hook off that gap.

**What's the actual output?**
One CSV. Same list you put in, plus a new column with a ready-to-send hook per company. The original export is left untouched, we only append, so nothing gets lost if we re-run.

**What's the hook we're selling?**
When someone asks an AI "best X for Y," it names a handful of companies. If the target isn't one of them but two of their competitors are, that's a gap they usually don't know exists. The hook is us telling them exactly which prompts they're missing from and who's winning them.

**Why build this instead of just using the existing linkfarm pipeline?**
It reuses linkfarm's plumbing (the batch runner, checkpointing, the CSV conventions, the fail-closed pattern) but the payload is different. Linkfarm's angle is bad backlinks. This one's angle is AI visibility, which is newer and harder for a prospect to dismiss. The two hooks get combined at the end.

## Finding competitors

**How do we decide who a company's competitors are?**
We read their homepage, pull the title tag to work out what they do, then run that as a Google search in their own country. Whoever ranks organically alongside them is competing for the same buyers. We take the top few and drop the noise.

**Why not just use Semrush's competitor tool?**
We tried the logic behind it and it was unreliable, it kept returning sites that aren't real competitors. Live search rankings for the company's actual market are more accurate, so we went with that on purpose. It's the one part of the process where we deliberately don't trust Semrush's automation.

**Is the Googling done by hand?**
Right now, the search step is. Everything around it is automated. The tool reads every homepage, works out the search term, and builds a worklist with the exact search per company pre-filled. A person just runs those searches and pastes back who they see. As soon as we connect a paid search API, that human step disappears and nothing else changes.

**Why is it manual at all, why not just script the Google searches?**
Hammering Google directly at scale gets the IP blocked fast, and scraping it is against their terms. The safe way to automate it is a paid SERP provider (DataForSEO, SerpAPI, or Semrush's own SERP endpoint). Until one is wired up, the tool refuses to fake it and falls back to the manual worklist. That's a design choice, not a missing feature.

**What stops garbage like Amazon or Wikipedia getting counted as a competitor?**
A host filter. On the way back in, every pasted result gets normalized to its bare domain, then anything on the exclude list (Amazon, Wikipedia, LinkedIn, Reddit, G2, Trustpilot, Crunchbase, the usual directories and marketplaces) is stripped, along with the target's own domain. Subdomains count too, so `en.wikipedia.org` gets caught, not just `wikipedia.org`.

**How many competitors do we keep?**
Two minimum, five maximum. If a company comes back with fewer than two real competitors after filtering, it gets skipped rather than guessed at. No point building a "your rivals beat you" hook when you can only name one rival.

**Does market matter?**
Yes, and it's per-row. A company's competitors in Hong Kong aren't the same as in the UK, so the search runs against the right country each time (HK, SG, UK, AU). AU is reserved for the AI KYB Agent campaign specifically.

## The Semrush / hooks half

**Where do the hooks actually come from?**
From one Semrush report: Competitor Research, Topics and Prompts, the "Missing" view. That lists the exact prompts where AI platforms mention a competitor but not the target. That list is the hook payload. Everything else is packaging.

**Do we need a Semrush API or a specific plan for this?**
Depends which path we run. If we're on a plan with API access, the tool pulls the Missing report programmatically. If not, it generates a capture worklist (the target, its competitors, and the exact report URL with filters set) and a person captures it from the browser, screenshots and all. Both paths feed the same downstream step, so the hook-writing code doesn't care how the data got there.

**Which path are we on now?**
The manual one, by default. It's the safe branch. Flipping to the API path is a config change once we confirm the plan tier, not a rewrite.

**How do we know the hook isn't just the AI making things up?**
There's a verify step before anything is allowed into the output file. The hook gets checked against what Semrush actually rendered, not against whatever the model said in its own reply. If the data doesn't back the claim, the row doesn't ship. This is the single most important guardrail in the whole thing, because a confidently wrong hook is worse than no hook.

## Reliability and safety

**What happens if the AI call fails mid-run?**
The company gets skipped and logged, never passed through. Every Claude call goes through one wrapper that returns an explicit ok/not-ok. On not-ok, the caller drops the row. This is different from the old linkfarm behavior, which defaulted to keeping a company when its check errored out. Here we fail closed, an unverified company never makes it to the output.

**What about the em dash thing?**
Every generated hook runs through a strip step that removes em and en dashes before it's written out. Em dashes are a tell that copy was machine-written, so they don't ship. That's enforced in code, not left to the prompt.

**If a run dies halfway through, do we start over?**
No. Every stage checkpoints to disk as it goes and picks up where it left off on re-run. The checkpoint clears itself only on a clean finish, so a completed job does start fresh if you run it again (worth knowing before you re-spend on a finished batch).

**What model does it use, and can that drift between scripts?**
It can't. The model string lives in exactly one config value and every stage reads from it. No script hardcodes its own. Change it in one place and the whole pipeline moves together. Currently it's Haiku, which is cheap and fine for classification and short-copy generation. Bumping the hook step to a stronger model later is a one-line change.

## Cost and scale

**What does a run cost?**
Two cost centers. Claude calls are cheap on Haiku, roughly one call per company for the hook, plus small classification calls. Semrush is the bigger variable and depends entirely on which access path we're on, the API path bills against the plan, the manual path costs human time instead of units. The SERP provider, once connected, is a per-search cost we'll size when we pick one.

**How fast is it?**
The automated stages are threaded and run in parallel, so the homepage reads and API calls are quick. The bottleneck is whatever's manual, which right now is the Google searches and (on the default path) the Semrush captures. Those scale with people, not code, which is exactly why the plan is to automate them behind the two config flags as soon as the providers are available.

**Can we test small before committing to the full list?**
Yes, and you should. The intended flow is a segment run of five to ten companies, eyeball the competitors and the hooks by hand, then scale once it looks sane. Both manual steps are built to run on a small batch first.

## Where it stands

**What's actually working today?**
The competitor-finding half. Reading homepages, extracting the search term, building the worklist, and ingesting and cleaning the results back into a competitor list. It's been run against real sites and behaves.

**What's not built yet?**
The Semrush half. Pulling the AI-visibility gap and writing the hook off it are designed and speced but not coded. So today you can produce a clean competitor list, not a finished hook.

**What's the next piece of work?**
The Semrush capture path, mirroring the manual competitor flow that already works: generate a capture worklist, a person pulls the Missing report, a second script ingests it. After that, the hook composition and the verify step.

## Ops

**Where do I change settings?**
One file, `config.py`. Model, keys, thresholds, the market list, and the two path flags all live there. Nothing worth tuning is buried in a stage script.

**Any gotcha about where it runs?**
The Semrush key is IP-whitelisted, so it has to run from the normal machine. A cloud box with a rotating IP will fail every Semrush call. Same constraint linkfarm has.

**What files do what?**
`config.py` (all settings), `common.py` (shared plumbing: the Claude wrapper, the dash stripper, the batch runner, CSV helpers), `stages.py` (the homepage-to-keyword logic), `build_competitor_worklist.py` and `ingest_competitor_worklist.py` (the manual competitor pass, in and out), `aiv_pipeline.py` (the orchestrator that ties it together). Input CSVs go in `input/`, results in `output/`, capture worklists in `worklists/`.
