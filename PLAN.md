# Job Aggregator — Project Plan

## Vision

An open-source job aggregator for job seekers. It finds companies, collects
their open jobs from ATS feeds, matches those jobs against the user's
profile and resumes, and shows a daily dashboard of top matches (e.g. 9am,
top 3–5 to apply to). The user reviews and submits every application
themselves — this tool never applies on its own.

## Principles

- **Free core that works with no AI**: aggregation, filters, Fit Quotient,
  and the dashboard all work without calling any model.
- **Claude is an optional upgrade**: Job Score and application prep use the
  model, but the core pipeline doesn't depend on them.
- **Code for anything deterministic, the model only for judgment.**
- **Hosting-ready but not hosting-built**: the engine (`job_agent/`) is kept
  separate from the dashboard; data is tied to a user ID; paths are
  configurable — so this could run hosted for multiple users later, even
  though today it's built for one person running it locally.
- **Low cost, no terminal after install**, with the eventual goal of a
  double-click install.
- **Never auto-submit applications, create accounts, or solve CAPTCHAs.**

## Architecture

This is a **pipeline**, not a live web app with a database — it runs as
scheduled batch steps that write plain data files, and the dashboard just
reads the latest files. Think of it as an assembly line: each stage reads
what the previous stage produced and hands off a file to the next stage.

1. **Company Finder** (weekly) → builds/updates a watchlist of companies
   and which ATS each one uses.
2. **Job Finder** (daily) → pulls raw postings from each watched company's
   ATS feed, normalizes them into one standard job format, dedups, and
   diffs against the previous run (new/unchanged/edited/gone).
3. **Funnel** → a cheap title-keyword pre-filter first (not location —
   see Key decisions), then Fit Quotient (still code — resume/JD keyword
   overlap), narrowing to the top ~20 — only those go on to Job Score,
   where the model gets involved.
4. **Dashboard** → a thin local web app that only *reads* the latest
   output files and displays them; no pipeline logic lives there.
5. **Scheduler** → a macOS `launchd` job triggers the pipeline (fetch →
   track → Funnel, the free code-only half) automatically every day at
   9am. It can't trigger Job Score — that's the model reading
   `rubric.md`, which needs Claude to actually be invoked — so scoring
   still happens when you ask Claude to score the pending jobs.

**Where the model fits in**: `job_agent` will expose an **MCP server**
(step 3d) — the structured doorway Claude uses to call into the engine's
data and functions, instead of operating freeform. The model is only
invoked for the two judgment calls (Job Score, application prep); fetching,
filtering, and deduping stay pure deterministic code. **Job Score is not
a Python function** — the model computes it itself by reading `rubric.md`
and `profile.yaml` directly and following the rubric exactly (see
`CLAUDE.md`), the same way it already did before this engine existed.

## Key decisions

- **Two-step discovery**: a weekly **Company Finder** followed by a daily
  **Job Finder**.
- **Sources, in order**: Greenhouse, Lever, and Ashby first; Workday also
  supported (detection added — its job API is real but unofficial:
  undocumented, unversioned, and called with POST instead of GET like the
  other three — fetching it lands at step 4 alongside the others); HN
  Who's Hiring and YC for automated company discovery (step 9, both via
  real official/documented APIs). **VC portfolio pages are NOT an
  automated source** — hundreds of different site layouts means parsing
  them reliably is a judgment call, not deterministic code; ask Claude to
  check a specific VC's portfolio page directly instead. LinkedIn last,
  as a private, local-only, read-only plugin that runs once a day.
- **Daily runs diff against the previous run**: jobs are marked new,
  unchanged, edited, or gone. A job is marked closed after 2 consecutive
  misses, and reposts are flagged.
- **Funnel**: a cheap title-keyword pre-filter in code, then Fit Quotient
  (code), then Job Score (model-based) on only the top ~20 candidates —
  to keep model usage cheap. **Location filtering is NOT done in code.**
  `rubric.md`'s own "Location rules" require real judgment (e.g. is a
  remote job actually restricted to a non-US country?) that simple code
  can't reliably make — that stays entirely with the model, at Job Score
  time. Code only ever does the cheap title pre-filter, for cost control
  (see Architecture → Funnel).
- **Two scores**:
  - **Fit Quotient**: keyword-overlap percentage between resume and job
    description, computed in code only, no model.
  - **Job Score**: a rubric-based score computed by the model, run only on
    the top ~20 jobs that pass Fit Quotient.
- **Locations**: a ranked list of preferred locations plus an exclude list;
  every job is labeled with a `work_mode` (remote/hybrid/onsite).
- **Dashboard never pads results**: it shows fewer matches rather than
  padding with weak ones.
- **Settings tab** in the dashboard, built for non-technical users.
- **Dashboard screens are React** (decided Dec 2026, replacing the Jinja2
  pages step by step). Vite + React + TypeScript + Tailwind + shadcn/ui,
  compiled into plain files that the existing FastAPI server hands out —
  still one Python server, and Node is only needed to *build* the
  screens, never to use them daily. Not Next.js: most of its features
  need its own always-running Node server, which only pays off when
  hosting for many users. In-app chat with Claude is a separate,
  not-yet-made decision: it needs the user's own Anthropic API key and
  costs per use, so it stays optional (see "Claude is an optional
  upgrade").
- **Resume required at setup** — the pipeline doesn't run without one.

## Roadmap

1. *(done — see Current status)*
2. *(done — see Current status)*
3. *(done — see Current status)* **Company Finder**
   - 3a. Python project scaffolding with `uv`
   - 3b. ATS detector
   - 3c. Company watchlist
   - 3d. First MCP server
4. *(done — see Current status)* **Job Finder**: Greenhouse/Lever/Ashby/Workday
   feeds, a standard job format, deduplication, daily comparison
   (new/unchanged/edited/gone)
5. *(done — see Current status)* **Funnel and Job Score**
6. *(done — see Current status)* **Dashboard** (web app, run on the user's Mac) with a Settings tab
7. *(done — see Current status)* **9am scheduled run**
8. *(done — see Current status)* **Fit Quotient and best-resume pick**
9. *(done — see Current status)* **More sources and company discovery**
10. **Bulk prepare** (application prep assistance across several jobs)
11. **LinkedIn private plugin**

**Later / someday**: build-a-resume-with-me, warm-intro finder, easy
double-click install, hosted version.

**Ideas borrowed from Jack & Jill** (an AI job-search product looked at
in Dec 2026 — not committed to yet, just candidates to pick from):

- **Company growth signals.** Rank companies by whether they're
  growing. The free half is already in our data: `tracking.py` records
  each watched company's jobs daily, so "open roles now vs. a month ago"
  (hiring speed) is plain code — but only for companies *already* on the
  watchlist, so it helps rank or prune the list, not find new companies.
  Judging companies not yet on the list by funding or headcount growth
  needs either a paid data source or the model searching the web, so
  that half is optional.
- **Application simulator.** Show how a job's screening software and a
  recruiter's first read would see a resume against one posting. The
  screening-software half is code we mostly have (Fit Quotient,
  `get_missing_keywords`); the recruiter's-read half is model judgment.
  Fits with the resume-tailoring flow already started.
- **"New this week" on the dashboard.** Every job already carries
  `age_days` (days since we first saw it), so this is a free, code-only
  filter — no model needed.

## File structure

Kept up to date as real folders/files are added (not every tiny file —
just the shape of the project).

```
Job Aggregator/
├── PLAN.md              — this file
├── CLAUDE.md            — agent rules for this project (committed, shared)
├── CLAUDE.local.md      — personal preferences (gitignored, not shared)
├── .gitignore
├── profile.yaml         — your real preferences (gitignored, private)
├── profile.example.yaml — template version (committed)
├── rubric.md            — your real Job Score rubric (gitignored, private)
├── rubric.example.md    — template version (committed)
├── setup_questions.md   — questions used to build profile.yaml
├── my-job-search/       — resumes + known_resumes.txt (gitignored, private)
├── .claude/launch.json  — lets Claude preview the dashboard dev server
├── install.sh           — one command: deps for both projects + schedules the 9am run
├── dashboard/           — the web app (step 6), its OWN uv project — never
│   │                      imports job_agent's Python, only reads its JSON/YAML
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── src/dashboard/
│   │   ├── config.py    — paths to job_agent's data files + profile.yaml
│   │   ├── main.py      — FastAPI: "/api/jobs" (JSON for React), serves the React app at "/app";
│   │   │                  old Jinja2 pages "/" and "/settings" still here until replaced
│   │   ├── templates/   — old Jinja2 HTML
│   │   └── static/style.css
│   └── web/             — the React screens (Vite + TypeScript + Tailwind + shadcn/ui);
│                          `npm run build` compiles them into web/dist (gitignored)
└── job_agent/           — the engine (step 3+), separate from the dashboard
    ├── pyproject.toml   — project metadata + dependencies
    ├── uv.lock          — exact locked dependency versions
    ├── .python-version  — Python version for this project (3.13)
    ├── README.md
    └── src/job_agent/
        ├── __init__.py  — placeholder entry point
        ├── ats.py       — ATS detector (Greenhouse/Lever/Ashby)
        ├── watchlist.py — tracked companies (data/watchlist.json, gitignored)
        ├── mcp_server.py — MCP server exposing watchlist tools to Claude
        ├── jobs.py      — standard Job format + fetchers; dedup + merges same-role-different-location postings
        ├── tracking.py  — daily diff (new/unchanged/edited/gone/repost), data/jobs/*.json
        ├── funnel.py    — title pre-filter + Fit Quotient (reads ../profile.yaml, ../my-job-search/)
        ├── pipeline.py  — orchestrates watchlist→fetch→track→funnel, writes data/pending_scoring.json
        ├── scoring.py   — persists Job Score results the MODEL computes, data/scored_results.json
        ├── scheduled_run.py — entry point launchd calls: runs the pipeline once, logs a summary
        ├── scheduler.py — install/uninstall the real launchd job (writes ~/Library/LaunchAgents/)
        ├── resume_copies.py — resume copy bookkeeping (CLAUDE.md's rules); MODEL reads/writes the Markdown itself
        └── discovery.py — company discovery from HN Who's Hiring + YC's public APIs
    └── tests/           — pytest suite (fakes.py stands in for the network)
```

## Current status

- **Automated tests added**: `job_agent/tests/` (`pytest`, run with
  `uv run pytest` from `job_agent/`) — 29 tests covering `ats.py`,
  `watchlist.py`, `jobs.py` (all four fetchers, plus the Workday pagination
  and rate-limit bugs as permanent regression tests), and `tracking.py`'s
  full diff lifecycle. All network calls are faked (`tests/fakes.py`), so
  the suite runs in about a second with no live API dependency.

- **Step 2 is done, confirmed**: `profile.yaml`, `rubric.md`, and real
  resumes are now physically present in this project (`my-job-search/`,
  all gitignored). They previously lived in a separate, disconnected
  repo (`~/code/job-agent/`, 10 commits) that was never merged with this
  one — that repo also had its own `CLAUDE.md` with operational rules
  this project hadn't seen yet (resume versioning with Markdown copies
  and a `known_resumes.txt` registry, `work_mode` string format, honesty
  and safety rules). That `CLAUDE.md` is now copied in here as the real
  one; `~/code/job-agent/` is retired but left untouched on disk as a
  backup, not deleted.
  - **Not yet built**: the resume-copy-versioning system `CLAUDE.md`
    describes (Markdown copies of PDF/Word resumes, staleness refresh,
    `known_resumes.txt` tracking). This belongs with step 8
    ("Fit Quotient and best-resume pick").
- **Step 3a is done**: `job_agent/` scaffolded as a `uv`-managed Python
  project (Python 3.13, `src/job_agent/` package layout).
- **Step 3b is done**: ATS detector (`job_agent/src/job_agent/ats.py`) —
  detects Greenhouse/Lever/Ashby/Workday from a known careers URL, or (for
  Greenhouse/Lever/Ashby only — Workday's URL can't be guessed) by
  guessing a slug from a company name/domain and probing each ATS's
  public API. Verified live against a real Workday site (NVIDIA).
- **Step 3c is done**: company watchlist (`job_agent/src/job_agent/watchlist.py`)
  — stores companies you add, tagged with their ATS via the detector.
  Saved as JSON at `job_agent/data/watchlist.json` (gitignored — personal
  data, not shared code).
- **Step 3d is done**: first MCP server (`job_agent/src/job_agent/mcp_server.py`),
  exposing `watchlist_add` and `watchlist_list` as tools — add companies by
  asking Claude instead of running Python. Run it with `uv run job-agent-mcp`.
  (Note: the `mcp` package did a breaking v2 API change after this plan was
  written — `FastMCP` is now `MCPServer`, imported from `mcp.server.mcpserver`.)
- **Open items**:
  - Confirm resume summaries.
  - Make must-haves specific (not generic).
- **Step 4 is done**: Job Finder.
  - A standard `Job` format plus fetchers for all four ATS types
    (`job_agent/src/job_agent/jobs.py`), verified against real companies.
    Two real Workday bugs found and fixed: it rejects `limit > 20` with
    a 400 (undocumented), and its `total` field is only correct on the
    *first* paginated page — every later page reports `total: 0` even
    with real postings still coming back, so the fetcher now captures
    `total` once, from page 1. Also hit Workday's Cloudflare-based rate
    limiting live while testing a large company (NVIDIA, ~2000 jobs ≈
    100 requests); added pacing (0.5s between pages) and one longer
    backoff-retry on a 429.
  - Dedup (`dedup_jobs` in `jobs.py`) and daily comparison
    (`job_agent/src/job_agent/tracking.py`) — each company's job state
    is persisted at `job_agent/data/jobs/{company}.json` (gitignored)
    and diffed on every run into new/unchanged/edited/gone/repost. A
    job missing from a run isn't immediately "gone" — it quietly gets a
    miss counter; only after 2 consecutive misses is it marked closed
    and reported as "gone". A job reappearing (same external_id, or a
    new id with the same title+location as a closed job) is flagged
    "repost" instead of "new". Verified end-to-end with a simulated
    4-run scenario covering every transition, plus a save/load
    round-trip check.
  - Each job also carries a `repost_count` (how many times it's been
    relisted) and `age_days` — days since we *first* saw this job,
    counted from its original listing and never reset by a repost or a
    closed gap in between. Together these double as an indirect
    "phantom job" signal: a listing open unusually long, or reposted
    several times, may be evergreen rather than an actively-filled role
    — useful input for Job Score later.
- **Step 5 is done (the code half — Job Score itself needs no code, see
  Architecture)**: the Funnel (`job_agent/src/job_agent/funnel.py`).
  - **Discovered along the way**: `Job` never captured description text
    at all until now — needed for Fit Quotient. Checked live rather than
    assumed: Greenhouse needs `?content=true` added to the same list
    call (free); Lever and Ashby already include it in the list response
    (free); Workday's list endpoint never includes it — getting it costs
    **one extra request per job** via a newly-found detail endpoint
    (`fetch_workday_description`), which is why a cheap pre-filter has to
    run before fetching descriptions, not after.
  - **Title pre-filter**: deliberately lenient keyword-overlap check
    against `profile.yaml`'s `target_titles` (e.g. shares the word "Head"
    with "Head of Product" is enough to pass) — it exists only for cost
    control, not precision. Real title/seniority precision is Job
    Score's job (25-point criterion in `rubric.md`), not the Funnel's.
  - **Location filtering is NOT done here** — see Key decisions.
  - **Fit Quotient**: % of a resume's significant words found in a job's
    description, using the union of keywords across every resume `.md`
    file in `my-job-search/resumes/` (picking the single *best* resume
    per job is step 8's job, not this one).
  - Verified against real companies (Stripe, Palantir, Ramp) using the
    real `profile.yaml` and real resumes, plus 14 new pytest tests.
- **Orchestration added** (discovered missing while starting step 6 —
  the plan said the Dashboard reads "the latest output files," but no
  such file existed): `job_agent/src/job_agent/pipeline.py` ties
  watchlist → fetch → track → Funnel together into one run, writing
  candidates (with Fit Quotient, no Job Score yet) to
  `job_agent/data/pending_scoring.json`. One company failing to fetch
  doesn't stop the others — it's recorded in the run's `errors` list.
  - **Job Score flow**: `scoring.py` persists Job Score results to
    `job_agent/data/scored_results.json`, keyed by company + external_id.
    It never computes a score itself — three new MCP tools wire this
    together: `run_daily_pipeline` (runs the pipeline),
    `get_pending_scoring` (lists candidates awaiting a score), and
    `score_job` (records one job's score after the model computes it by
    reading `rubric.md`/`profile.yaml` directly). Verified end-to-end
    through the actual MCP tool-call interface, not just the underlying
    functions — caught a real gotcha doing this: a tool returning a
    list comes back as `structured_content["result"]`, not as one JSON
    string in `content[0].text` (that only holds a single item).
  - The real watchlist was seeded with 3 real companies (Stripe,
    Palantir, Ramp) to test this end-to-end — confirmed kept as the
    starting watchlist.
  - 9 new pytest tests (mocked, no live network).
- **Step 6 is done**: the Dashboard (`dashboard/`), its own `uv` project
  (Python 3.13, matching `job_agent`) that never imports `job_agent`'s
  Python — it only reads `job_agent/data/scored_results.json` and
  `job_agent/data/pending_scoring.json`, and reads/writes `profile.yaml`
  directly, to keep the engine/dashboard separation real.
  - **Stack choice**: FastAPI, chosen over Flask or plain stdlib for the
    scaling context the plan already anticipates ("hosted version
    someday") — FastAPI's async model serves more concurrent users per
    dollar of server than Flask's synchronous one if this is ever
    hosted; for today's single local user, the effort is about the same
    as Flask. No separate JS framework — server-rendered Jinja2 HTML.
  - **"/" (today's matches)**: reads `scored_results.json`, sorted
    Strong → Maybe → Skip → not enough information, then by score. Shows
    a "N jobs pending" notice from `pending_scoring.json`. Shows nothing
    invented — an empty result stays empty (no padding), matching the
    "never pads results" decision.
  - **"/settings"**: a form over `profile.yaml`'s fields (list fields as
    one-item-per-line textareas). **Known trade-off**: saving rewrites
    the file with plain `yaml.safe_dump`, which does not preserve the
    original file's helpful comments — accepted since the Settings UI's
    own labels now explain each field instead.
  - Run with `uv run --directory dashboard dashboard` (or via
    `.claude/launch.json`'s "dashboard" config) → http://localhost:8420.
  - Verified live in a real browser against real `profile.yaml` data,
    plus 8 new pytest tests (the Settings save path tested against a
    temp file, never the real `profile.yaml`, via `TestClient` +
    `monkeypatch` — a real save was almost tested by just clicking the
    button in the browser, but the auto-mode permission system
    correctly flagged that as a destructive action on a real file).
- **Step 7 is done**: the 9am scheduled run.
  - **Decision made (was flagged "not yet decided")**: macOS `launchd`,
    not a loop script — the only one of the two that satisfies "no
    terminal after install"; a loop script would need to run forever in
    an open terminal, which a Mac sleeping or restarting would break.
  - **Only automates the free, code-only half** (fetch → track → Funnel,
    via `job_agent/src/job_agent/scheduled_run.py`). Job Score can't be
    triggered by `launchd` alone — it's the model reading `rubric.md`,
    which needs Claude actually invoked. Scoring still happens when you
    ask Claude to score the pending jobs; a fully automated version of
    that would need a separately-scheduled Claude session, which is a
    further, optional, separately-costed step, not bundled into this one.
  - `job_agent/src/job_agent/scheduler.py` installs/removes the real
    launchd job (writes `~/Library/LaunchAgents/com.jobaggregator.dailyrun.plist`,
    runs via `launchctl`). Installing/removing this is a real standing
    system change outside the project, so it was done only after asking
    first — and the auto-mode permission system itself caught and
    blocked an attempt to run `install.sh` directly, correctly treating
    it as touching real system state; the user ran it themselves in
    their own terminal instead.
  - `install.sh` at the project root: one command that installs both
    projects' dependencies and schedules the daily run. A true
    double-click `.app` installer is a separate, bigger "Later" item
    (packaging, code-signing) — this is a single terminal command, not
    that.
  - 5 new pytest tests for the plist-generation and install/uninstall
    logic, with `subprocess.run` mocked and paths redirected to a temp
    directory — none of them touch the real system. Verified for real
    afterward with `job-agent-scheduler-status`, confirming the actual
    installed job's `uv` path, project path, and 9:00am schedule.
- **Step 8 is done**: Fit Quotient refinement and best-resume pick.
  - **Fit Quotient is now per-resume, not pooled**: `funnel.load_resumes`
    returns each resume's keywords separately (was one union across all
    resumes); `best_fit_quotient` scores a job against every resume and
    returns whichever fits best. Candidates now carry a `best_resume`
    field alongside `fit_quotient`. Verified against real Stripe jobs:
    scores rose from ~24% (pooled) to ~30% (best single resume) — picking
    one resume instead of diluting across several genuinely changes the
    number, not just an implementation detail.
  - **Resume-copy-versioning system built** (`resume_copies.py`, the
    piece flagged missing back at step 2): detects — never performs —
    the bookkeeping `CLAUDE.md` describes: PDF/Word resumes needing a
    Markdown copy, stale copies, resumes not yet in
    `known_resumes.txt`, and orphaned copies. The actual reading of a
    PDF/Word resume and writing readable Markdown stays the model's job
    (matches "code for anything deterministic, model only for judgment"
    — OCR/content-extraction-with-good-formatting is judgment, file
    bookkeeping isn't). Exposed as four MCP tools: `check_resumes`,
    `save_resume_copy`, `mark_resume_known`, `delete_orphaned_resume_copy`.
  - `CLAUDE.md` updated — it still said "Fit Quotient... isn't built yet"
    and told the model never to report one, both stale since step 5;
    also pointed the "Resume copies" section at the new MCP tools.
  - Verified the real resumes folder is currently clean (no stale/missing
    copies) via `scan_resumes()`, plus 14 new pytest tests for the
    bookkeeping logic and updates to the funnel/pipeline tests for the
    new per-resume shape. 75 tests passing total.
- **Step 9 is done**: automated company discovery (`discovery.py`).
  - **HN Who's Hiring**: uses HN's official Firebase API (no scraping,
    no ToS concern). Finds the right monthly thread by title — the
    `whoishiring` account posts 3 threads a month (hiring, who wants to
    be hired, freelancer), so "most recent submission" alone wasn't
    enough. Company-name extraction is best-effort (`"Name | field |
    ..."` convention, not followed by every poster) — verified live
    against the real November 2026 thread: 215 of 300 comments yielded
    a name-shaped first field; posts that don't follow the convention
    simply fail ATS detection later and get skipped, never silently
    trusted as real.
  - **YC**: uses YC's own public companies API
    (`api.ycombinator.com/v0.1/companies`), filtered by explicit batch
    names (e.g. `["W27"]`) — never guessed, since YC's batch-naming
    convention could change and guessing risks silently fetching
    nothing. Filters to `status: "Active"` only.
  - **VC portfolio pages are explicitly NOT built as code** — see Key
    decisions. Hundreds of different site layouts makes a generic
    scraper unreliable; this is a judgment call for Claude to do
    conversationally per-VC, not a deterministic pipeline.
  - **Only adds a discovered company if an ATS is actually found** —
    matches "dashboard never pads results": a company we can't fetch
    jobs from is clutter, not a lead. Deduplicates against both the
    existing watchlist and within the candidate list itself.
  - Exposed as two MCP tools: `discover_companies_hn`,
    `discover_companies_yc`. Verified live: YC's W27 batch (15 real
    companies) and a deliberately small, hand-picked test set for
    `add_discovered_companies` (one real company — Fly.io, found on
    Lever and added — plus one already-watchlisted duplicate and one
    fake name) rather than running full ATS detection against all 215
    HN candidates, which would have sent on the order of a thousand
    probe requests at Greenhouse/Lever/Ashby in one burst.
  - 6 new pytest tests, all against faked responses. 81 tests passing
    total. Fly.io was genuinely added to the real watchlist by this
    testing — confirmed kept as part of the watchlist.
- **Real bug found and fixed, post-step-9, via an actual live demo**:
  the Funnel's top-20 cutoff ranked candidates by Fit Quotient *alone*,
  which has zero awareness of title precision or location. Live against
  Stripe's real 792 jobs: "Head of AMER Startups (AI Sales)" — an
  irrelevant Sales role sharing only the generic word "Head" with
  `target_titles` — outranked all 42 of the real, 35+ of them explicitly
  remote, Product Manager roles on Fit Quotient (31.6 vs 12.9–30.7), and
  **none of those 42 survived the top-20 cutoff.** Caught only because
  the user pushed back hard on a demo result that didn't match their
  gut sense, and asked for the actual numbers rather than accepting the
  explanation.
  - **Fix**: `funnel.py`'s ranking now blends Fit Quotient with two new
    signals — `title_match_strength` (word-overlap *count* with the
    best-matching target title, not just "shares one word" from the
    pre-filter) and `location_rank_bonus` (a rough bonus from
    `profile.yaml`'s `locations.ranked`, same point scale as `rubric.md`'s
    own Location fit — NOT the full judgment-based exclusion rubric.md
    does, which still stays with the model). `prefilter_by_title` and
    `title_matches` are unchanged — this only changes ranking *after*
    that filter, not what survives it.
  - **Verified the fix live**, same real Stripe data: the new top 20 is
    now almost entirely genuine, mostly-remote Product Manager roles;
    every irrelevant "Head of X" Sales/Finance/Marketing role is gone.
  - 9 new pytest tests, including a regression test using the real
    numbers from this bug (a realistic ~10-point Fit Quotient gap, not
    an exaggerated one) to make sure this can't silently regress. 88
    tests passing total. Re-ran the real pipeline afterward to refresh
    `pending_scoring.json` with the corrected ranking.
  - **Also fixed while demoing**: the dashboard's table wrapped titles
    badly on narrow viewports instead of scrolling horizontally, plus a
    stylesheet caching issue.
- **Same-role-different-location postings now merge into one entry**
  (`jobs.merge_location_variants`), found right after the ranking fix
  by checking the real data further. Two real patterns, verified live:
  Palantir posts one listing per city for the same role (e.g. "Forward
  Deployed Software Engineer - US Government" was 2 separate postings
  with different ids, one per city — other similar titles had up to 8);
  Stripe posts the literal same multi-city listing twice under
  different ids. Both now collapse to one Job with every distinct
  location combined (`"New York, NY; Chicago, IL"`), keyed by company +
  exact title — identical location strings collapse rather than
  duplicating, and the lowest external_id (sorted) is kept as the
  canonical id/url/description, so this is deterministic across runs.
  Runs automatically inside `fetch_jobs`, right after the existing
  exact-id dedup, so every caller (pipeline, tracking) benefits without
  changes elsewhere. 5 new pytest tests; 93 tests passing total. Re-ran
  the real pipeline afterward.
- **Stale scored jobs now get pruned automatically.** Found live, right
  after the ranking fix: a job the model scored once stayed on the
  dashboard forever — nothing ever removed it from `scored_results.json`,
  even after a job fell out of the current candidate pool entirely (the
  Stripe Sales role from the ranking-fix demo had zero matches in a
  fresh pipeline run, yet was still showing as "Skip" on the dashboard).
  `scoring.prune_stale_scores` removes any scored entry whose
  `(company, external_id)` isn't in the latest `pending_scoring.json` —
  whether the job actually closed or simply didn't rank into today's
  top N — and now runs automatically at the end of every
  `run_pipeline()` call, so it happens on the real 9am schedule too, not
  just when asked. `scheduled_run.py`'s log line now reports how many
  were pruned, and each pruned title. Verified live: added a
  deliberately fake stale score, confirmed the next real pipeline run
  removed it and logged `PRUNED: A Fake Stale Job`. Also cleaned up a
  now-redundant `dedup_jobs` call in `pipeline.py` (`fetch_jobs` already
  dedupes internally since the location-merge fix). 7 new pytest tests;
  97 tests passing total.
- **Resume-tailoring conversation started** ("build-a-resume-with-me" from
  Later/someday, not roadmap step 10 — that's still "Bulk prepare" below,
  unbuilt; a prior in-progress commit had mislabeled this as step 10,
  now fixed): `funnel.missing_keywords` finds words a job description
  uses that a resume doesn't, and `missing_keywords_for_candidate` does
  the same starting from a `pending_scoring.json` entry and its own
  `best_resume` pick. Exposed as the `get_missing_keywords` MCP tool.
  `CLAUDE.md`'s new "Tailoring a resume for a specific job" section
  covers the actual conversation: ask the user about each word before
  it goes in a draft, write drafts to a new file, never touch the real
  resume — plus an explicit override to skip the back-and-forth and just
  get the raw list if the user wants to edit manually. 6 new pytest
  tests; 103 tests passing total.
  - **Not yet built**: the part of the conversation flow that actually
    drafts the tailored resume file and walks through each word with the
    user — only the keyword-finding tool and the ground rules exist so
    far. No live run of the full conversation yet either.
- **Dashboard now shows unscored jobs too, ranked for free** — found
  missing while testing the pipeline live: the dashboard only ever
  showed scored jobs, so after a real `run_daily_pipeline` (100
  candidates, 6 real companies) it just said "not scored yet" and showed
  nothing, even though `PLAN.md`'s own "free core that works with no AI"
  principle says Fit Quotient and the dashboard shouldn't need Job Score
  (a model-driven, optional step) to be useful. A new "Not yet scored"
  table on `/` shows every pending job directly from
  `pending_scoring.json` — title, company, location, best resume — no
  Claude involved.
  - **Caught before shipping**: the obvious implementation (sort by
    `fit_quotient`) would have reintroduced the exact bug already fixed
    once for the Funnel's own top-20 cutoff — Fit Quotient alone has no
    idea whether a title is relevant, so irrelevant Anthropic/Ramp
    customer-success roles (fit ~30) briefly outranked the real Stripe
    Staff PM role (fit 27.6) in a live check. Fixed at the source instead
    of patching around it: `run_funnel` now returns its already-computed
    combined ranking (`funnel_rank` — Fit Quotient blended with
    title-match strength and location, previously calculated only
    in-memory and discarded) as a 4th value per candidate;
    `pipeline.py` persists it to `pending_scoring.json`; the dashboard
    sorts by `funnel_rank`, not `fit_quotient`. Verified live after the
    fix: the real Stripe PM/Director roles sort correctly above the
    irrelevant customer-success postings.
  - 5 new pytest tests (2 dashboard, 1 funnel, 1 pipeline, plus an
    updated regression test); 109 job_agent + dashboard tests passing
    total.
  - Also recalibrated mid-conversation: Job Score was about to be
    batch-run across all 100 pending candidates by default. `PLAN.md`'s
    own "Claude is an optional upgrade" principle says that's backwards
    — Job Score should be used selectively, on jobs the user is actually
    considering, not as a routine sweep. This dashboard change is the
    correct fix for that, instead of just scoring faster.
- **`title_match_strength` fixed again — bag-of-words was still wrong,
  one level up.** Putting the unscored list directly on the dashboard
  (above) immediately surfaced a second real ranking bug the user
  caught live: `title_match_strength` counted ANY shared words between
  a job title and a target title, regardless of order, so "Sales
  Manager, Product- Fraud & Risk," "Product Marketing Manager," and
  "Product Operations Manager" ranked alongside real Staff Product
  Manager roles just for containing "product" and "manager"
  *somewhere*. Worse, the single generic word "manager" alone was
  enough for "Manager, Customer Success," "AI Outcomes Manager," and
  "Incident Response Manager" to pass the pre-filter and show up at
  all. Fixed properly, not patched: `title_match_strength` now finds
  the longest CONTIGUOUS run of shared words (real longest-common-
  substring over words, via `_longest_common_run`, using a new
  order-preserving `_tokens`) instead of set intersection, and a run of
  length 1 counts as zero — a single generic word carries no ranking
  weight on its own. `title_matches` (the initial fetch-stage
  pre-filter) is deliberately left untouched — it's intentionally
  lenient for a different reason (avoiding missing real matches before
  paying Workday's per-job description-fetch cost; moot for the
  current all-Greenhouse/Lever/Ashby watchlist, but could matter again
  if a Workday company gets added) and this is a separate concern from
  ranking quality.
  - Verified live, same real 100-candidate pipeline run: all of the
    above titles dropped out of the top 20 entirely; the list is now
    genuine PM/Forward-Deployed roles only.
  - **Known remaining limit, not fixed**: "Forward Deployed AI
    Accelerator, Marketing" still shares the real 2-word phrase
    "forward deployed" with target title "Forward Deployed PM" and
    still ranks on title alone — title text can't distinguish an actual
    forward-deployed PM role from an unrelated program that happens to
    use the same two words. This needs reading the posting, which is
    Job Score's job (the rubric's Title fit criterion), not the
    Funnel's — consistent with how every other title-precision
    decision in this project has been drawn.
  - 5 new/updated pytest tests; 106 job_agent tests passing total.
- **Posted date added to the dashboard.** `posted_at` was already
  captured for every job (`jobs.py`) but never shown. Its raw format
  differs by ATS — confirmed live: Greenhouse/Ashby/OpenAI give an ISO
  timestamp, Lever (Palantir) gives a raw Unix millisecond number
  (`"1738954423524"`) with no other indication it's a date at all.
  `dashboard/main.py`'s new `_format_posted_at` normalizes both to a
  plain date for the new "Posted" column; a format neither branch
  recognizes falls back to showing the raw value rather than hiding
  real data. 4 new pytest tests.
- **Found, not yet fixed**: Incident Response Manager's Fit Quotient
  (21.0) was real, just confusing — it matched against
  `Rootu_Joshi_Resume_Ethos.md`, a resume variant, not the usual
  `Rootu_Joshi_Resume2026.md`, and generic risk/operations words
  happened to overlap enough. Same root cause as the missing-keywords
  limitation already documented above: literal word overlap isn't real
  relevance. No code fix proposed for this one — it's a Fit Quotient
  limitation to keep in mind when reading the dashboard, not a bug.
- **AI-driven discovery grew two more ad hoc paths** (both reuse the
  existing `add_discovered_companies`/`discover_companies_by_name` —
  no new code needed for the ad hoc version of either):
  - **By company name**: the model searches the web or a VC's portfolio
    page for company names likely to match the user, then feeds them
    through `discover_companies_by_name`. Used so far on a free-text
    web search (17 companies added) and on Perplexity's "Target
    Companies" spreadsheet (102 companies verified against our own ATS
    detector and added — not trusted as-is).
  - **By open job posting, found live**: a Google search restricted to
    ATS-hosted pages (`site:boards.greenhouse.io OR site:jobs.lever.co
    OR site:jobs.ashbyhq.com OR site:apply.workable.com`) plus a title
    and location, found a real, currently-open role (Pair Team,
    added) — the result URL
    hands over the company, ATS, and slug directly, no guessing needed.
    Caught one real trap this way: a Lever board for "Jobgether" looked
    like a company but is actually a recruiting *service* reposting
    client roles — excluded rather than added, since the pipeline would
    otherwise show jobs under the wrong employer.
  - **Not yet built**: an automated, scheduled version of the job-
    posting search. That needs a real search API, since scraping
    Google's results page directly isn't reliable (CAPTCHAs) and isn't
    something this project will do. The real option is **Google's
    Custom Search JSON API** (free up to 100 queries/day, paid beyond
    that) — it supports the same `site:` OR query syntax plus
    `dateRestrict=d1` for "past 24 hours". Needs the user to set up
    their own API key (Claude can't create accounts), then a small
    `discover_from_google_search()` alongside the existing
    `discover_from_hn`/`discover_from_yc` in `discovery.py`.
- **New React dashboard, first screen built** (`dashboard/web/`, at
  http://localhost:8420/app). Inspired by Jack & Jill's layout, built
  from a mockup the user approved: a slim menu, a ranked job list with
  filters (All / Remote / Posted this week), and a detail panel.
  - **"Why it ranked"**: the detail panel breaks `funnel_rank` into its
    three real parts (Fit Quotient + title match × 15 + location
    bonus). The dashboard can't import the engine, so the engine now
    saves these parts itself: `funnel.funnel_rank_parts` (what
    `_funnel_rank` now sums) and a new `rank_parts` field in
    `pending_scoring.json`. Data from runs before this change has no
    `rank_parts`; the panel says so instead of guessing.
  - **`/api/jobs`**: the pending list as JSON, best first, with any Job
    Score attached, descriptions left out to keep it small.
  - ⌘K search over jobs and settings (switched from fuzzy matching to
    "every typed word must appear" after "radar" matched 86 unrelated
    titles), ↑/↓ or j/k to move through the list, dark mode, and an
    "Ask Claude" menu that copies a ready-made score or tailoring
    request to paste into Claude (the app itself doesn't call Claude).
  - Verified live in the browser against the real 205-job list. Bug
    caught there: this shadcn version's `CommandDialog` needs its
    contents wrapped in `<Command>`, or opening search blanks the page.
  - 2 new engine tests, 3 new dashboard tests.
  - **"Last updated" note**, added after testing the real 9am job by
    triggering it through launchd (it worked: 126 companies, 1,110
    candidates, 76 seconds — the first run on the full watchlist; the
    Dec 8 run had only covered 23). The log showed the 9am run never
    happened on Dec 5, 9, or 10, and nothing said so — likely the Mac
    being off or logged out (launchd only runs this job while logged
    in), not confirmed. `/api/status` reports when
    `pending_scoring.json` was last written; the job list says
    "Updated today at 10:15 AM", or shows an amber warning once that's
    over 25 hours old.
  - **Caching fix, found while testing that**: browsers kept an old
    copy of the app's start page after a rebuild, so they kept running
    the previous build. The server now tells browsers to re-check
    `/app` pages on every load (`Cache-Control: no-cache`); the
    compiled code files get a new name each build, so they stay cached.
  - 3 more dashboard tests (19 total).
  - **Settings screen in React** (`/app/#settings`, also from ⌘K):
    edits the same profile.yaml fields as the old page, through
    `GET`/`PUT /api/profile`. Lists are edited one entry per row;
    ranked locations get up/down arrows. Each field says what it
    affects. Only job titles and ranked locations change the free
    ranking (the pipeline code reads nothing else). Every other field
    is used only when Claude calculates a Job Score. The salary box
    accepts "180K", "$180,000" or "180000", and refuses anything
    else instead of guessing. Unsaved edits survive switching to
    Today, and the browser warns before closing with unsaved edits.
    Saving keeps fields the screen doesn't edit (`resumes_folder`,
    anything added by hand). Tested against a scratch copy of the
    example profile, never the real one. 4 more dashboard tests (23
    total).
  - **Saving keeps profile.yaml's comments** (fixed; both the old and
    new Settings pages used to drop them). Before saving, the server
    remembers the comment lines above each setting, writes the file,
    then puts each block back above the same setting. No new library:
    ruamel.yaml, the usual comment-keeping one, was tried first. It
    lost 11 of the example's 21 comments when a list changed length,
    because it ties a comment to the end of the list above it rather
    than to the setting below. Known limits: a comment at the end of a
    line (`key: value  # note`) or between list items isn't kept, and
    quotes around text are dropped (same meaning in YAML). Checked on
    a scratch copy of the real profile: all 16 comments and every
    value came through unchanged. 4 more tests (27 total).
  - **Not yet done**: removing the old Jinja2 pages (`/` still shows
    the old page, and `/settings` still works); `install.sh` doesn't
    build the React app yet, so a fresh copy needs `npm install && npm
    run build` in `dashboard/web` first; resume words matched/missing
    in the detail panel (both lists need a noise filter first — the
    raw lists include filler like "across" and salary numbers like
    "182").

---

*Keep this file updated as decisions change — it's the source of truth for
what this project is and why, across sessions.*
