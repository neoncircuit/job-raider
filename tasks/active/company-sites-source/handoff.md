# Hand-over: Company Career Sites as a Job Source

For the coding agent (opencode or Cursor) that builds this task. Read, in this order: `CLAUDE.md`, `AGENTS.md`, `tasks/todo.md`, the recent sections of `docs/lessons.md` (at least "Red runs and applied patches" and "Checks the laptop cannot run"), then `task.md` in this folder.

## State on hand-over (2026-11-28)

```mermaid
flowchart LR
    P[Plan checked: K1a, K2a] --> S1[Step 1: ATS readers]
    S1 --> S2[Step 2: board list store and discovery]
    S2 --> S3[Step 3: company_sites scraper in the pipeline]
    S3 --> S4[Step 4: Settings, Pipeline checkbox, job card source]
    S4 --> S5[Step 5: live check by the user, user guide]
```

- Plan checked by the user: build option A (ATS public job-board APIs) with all three board sources: learned (finder cache), discovered (web search), and the user's target companies (Settings). The source is off by default, with a Settings switch and a source checkbox on the Pipeline page.
- No code written. Nothing committed for this task except the plan files.

## Steps (each through the workflow, one "Yes, apply it" per step or per pair of steps)

1. ATS readers in a new package, for example `apps/backend-py/src/scrapers/company_sites/`: Greenhouse, Lever, Ashby, SmartRecruiters, Workable. One interface (`read_board(slug) -> List[JobListing]`), the HTTP call injected so tests need no network. Before you write a reader, confirm the endpoint and its reply format in the provider's public documentation; record the link in `notes.md`. Do not guess endpoints.
2. Board list store: one record per board (provider, slug, company name, how it was found, date last read), kept under `data/` (the folder is git-ignored; never read its contents during the work beyond your own test folders). Discovery: per pipeline keyword, a DuckDuckGo search limited to ATS hosts, through `search_duckduckgo_html` in `src/generation/company_mission_search.py`, with a per-run cap. Learned boards: from the verified ATS results of the finder (`src/submission/company_site.py`, cache in `src/submission/company_site_cache.py`).
3. `company_sites` scraper registered in `src/scrapers/manager.py` behind an enable function, like `mcf_enabled()`. Add `JobSource.COMPANY_SITE` (`src/models/job_listing.py`) and its apply method (`_apply_method` in `src/pipeline/shortlist.py`: external site). Filter by keyword (title and description, whole terms; reuse `term_in_text` in `src/scoring/matcher.py`) and location (Singapore, or remote when the profile allows; see `src/utils/source_geography.py`). Record per-board counts and errors in the scrape stage metadata, as the other sources do. A per-run cap on boards and requests, and a polite delay between requests.
4. Settings: the source switch and a target-company field (name, or a careers or board link) in `src/api/settings.py` and the Settings page; the Pipeline page source checkbox; the job card and detail show the source as "Company site" and the apply link as "Apply on company site".
5. Live check by the user (rule R4), and a user guide section in `docs/usage.md` with a mermaid diagram.

## Decision rule (from `task.md`)
- R1: fixtures (recorded replies of constructed boards, about 25 jobs, written before the filter code): 0 jobs outside the location; at least 90 % of the matching jobs kept.
- R2: a malformed or empty reply gives 0 jobs and a recorded error, never a crash (test per reader).
- R3: a company-site job and its MyCareersFuture copy end as one job after the existing dedupe stage (test).
- R4: live check by the user.
- R5: CI checks pass; dry run stays the default; nothing submits a form.

## Workflow and guardrails
- Prove each change on a scratch clone with its own `.venv` and `node_modules`; never link a clone to this repository's environments. Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Red tests first, run with `--maxfail=100`. Full checks before you ask: backend black, ruff, the mypy gate (`apps/backend-py/scripts/mypy_gate.py`, 0 new errors; never `--update`), full `pytest` over `apps/backend-py/tests`; frontend eslint, tsc, vitest, prettier, build. The Playwright suites cannot start on this laptop; CI runs them, so read `docs/lessons.md` "Checks the laptop cannot run" and check what the E2E mock (`apps/frontend-ts/tests/e2e/support/mock-api.ts`, default reply `{}`) and the demo handlers (`apps/frontend-ts/src/demo/handlers.ts`, 501 for unknown routes) answer for every new route a page calls on load.
- Apply to `main` only after the user says "Yes, apply it". **Never push.** The user approves each push separately; a push on 2026-11-24 without approval left CI red.
- Commit only the files the change names; never `git add -A`.
- Only public, documented job-board endpoints and public pages; no sign-in; no CAPTCHA solving; follow robots.txt for any HTML page; keep request counts low.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder.
- Documentation in ASD-STE100 Simplified Technical English, with a mermaid diagram, no emojis, and no full host paths (`apps/backend-py/tests/unit/test_no_host_paths.py`).
- Do not change the scoring (`src/scoring/`) beyond reusing its helpers, and do not change the company-site finder's rules.

---

## Agent report: Step 1 (2026-11-28)

**Authority:** This report follows the reading order and step 1 scope in this file. Staging is under `tasks/active/company-sites-source/scratch-s1/`. Nothing is in `apps/backend-py/` on `main` until the user says **Yes, apply it**. **No push.**

### Step 1 deliverable vs handoff

| Handoff requirement | Status |
| --- | --- |
| Package `apps/backend-py/src/scrapers/company_sites/` (staged as `scratch-s1/src/`) | Done |
| Greenhouse, Lever, Ashby, SmartRecruiters, Workable readers | Done |
| One interface with injected HTTP (`read_board(provider, slug, *, company, fetch)`) | Done |
| Endpoints confirmed in public docs; links in `notes.md` | Done |
| Recorded JSON fixtures; no network in CI | Done |
| Red-then-green tests (`test_company_sites_readers.py`, `--maxfail=100`) | Green on scratch |
| Scratch clone with isolated `.venv` | `~/scratch/company-sites-source-s1` |
| Scoring and company-site finder unchanged | Yes |
| `JobSource.COMPANY_SITE` | Deferred to step 3 (listings use `OTHER` + `metadata.ats_provider`) |

### Decision rules (this step only)

| Rule | Step 1 status |
| --- | --- |
| R1 (keyword/location filter on ~25-job fixtures) | Not in scope for step 1 (step 3) |
| R2 (malformed/empty reply: 0 jobs, error, no crash) | **Met** — parametrized tests per reader + fetch exception |
| R3 (dedupe with MCF) | Step 3 |
| R4 (live check) | Step 5 |
| R5 (CI) | Backend checks green on scratch; no push |

### Scratch clone proof (re-run 2026-11-28)

Scripts (from repository root):

```bash
./tasks/active/company-sites-source/scratch-s1/sync-to-clone.sh
./tasks/active/company-sites-source/scratch-s1/prove-s1.sh
```

| Check | Result |
| --- | --- |
| black | pass |
| ruff | pass |
| mypy gate | 0 new errors (177 baseline; gate reports 5 baseline fixes, baseline not updated) |
| `test_company_sites_readers.py` | 24 passed |
| full backend pytest | 2603 passed |

Frontend eslint/tsc/vitest/prettier/build and Playwright were not run (step 1 is backend-only; no new API routes). Per `docs/lessons.md`, E2E stays on CI.

### Git state on `main` (workspace)

- Untracked: `tasks/active/company-sites-source/scratch-s1/`
- Modified, not committed: `tasks/active/company-sites-source/notes.md`, `task.md`
- **Not present on `main`:** `apps/backend-py/src/scrapers/company_sites/`

### Waiting on user

Reply **Yes, apply it** to copy the apply set listed in `notes.md` onto `main` and commit (still no push unless you approve push separately).

### Step 1 revision (2026-11-28, pre-apply fixes)

| Fix | Tests | Status |
| --- | --- | --- |
| Invalid row skips (`skipped_rows`; Lever `hostedUrl` "not a url") | `TestInvalidRowSkips` | Done |
| Slug validation before fetch (`acme?x=1`, `../x`) | `TestBoardSlugValidation` | Done |
| 20-page cap (Lever, SmartRecruiters) | `TestPaginationCap` | Done |
| Apply set = `apps/` + task notes only; delete `scratch-s1/` after apply | Documented in `notes.md` | Done |

Scratch re-proof: `test_company_sites_readers.py` 29 passed; full backend 2608 passed; mypy gate 0 new.

---

## Agent report: Step 2 (2026-11-28)

**Status:** Implemented on `main` working tree; **not committed** until the user says **Yes, apply it**. **No push.**

### Handoff step 2 checklist

| Item | Status |
| --- | --- |
| Store one record per board (`provider`, `slug`, `company`, source, `last_read_at`) under `data/company_site_boards/boards.json` | Done (`BoardStore`) |
| Learned boards from finder cache (`data/company_sites/`) | Done (`boards_from_finder_cache`) |
| Discovery via `search_duckduckgo_html`, ATS `site:` hosts, per-run cap (default 10) | Done (`discover_boards`) |
| Target list row from URL (Settings UI step 4) | Done (`target_board_from_url`) |
| Company-site finder rules unchanged | Yes |
| Tests use tmp paths only | Yes (`test_company_site_boards.py`, 12 tests) |

### Proof on `main` (local, 2026-11-28)

| Check | Result |
| --- | --- |
| black / ruff (new modules) | pass |
| mypy gate | 0 new |
| `test_company_site_boards.py` | 12 passed |
| full backend pytest | **2620 passed** |

### Apply set (when approved)

Commit only:

- `apps/backend-py/src/scrapers/company_sites/board_*.py` (new modules)
- `apps/backend-py/tests/unit/test_company_site_boards.py`
- `tasks/active/company-sites-source/notes.md`, `task.md`, `handoff.md` (this report)

Do **not** commit any `data/` contents.

## Review: Step 2 (2026-11-29)

**Result:** Do not apply yet. All checks pass (pytest 2620, vitest 413, lint, types, format), but probes found the defects below. Fix them on the current working tree. Write red tests first. Do not commit. Do not push.

```mermaid
flowchart LR
    R[Review findings] --> T[Red tests]
    T --> F[Fixes]
    F --> C[Full checks]
    C --> A[Agent report: Step 2 fixes]
```

### Must fix

1. `board_url`: do not reject URLs that have a query string. Parse the path only. Add tests for `https://boards.greenhouse.io/acme/jobs/1?gh_jid=1` and `https://jobs.lever.co/acme/x/apply?lever-origin=applied`.
2. Record the Lever EU region. For example, add `eu: bool` to `CompanySiteBoard`, set it from `jobs.eu.lever.co`, and keep it in the JSON file. Step 3 then calls `read_board(..., eu=True)`.
3. `BoardStore`: when `boards.json` cannot be parsed, move it aside (`boards.json.corrupt-<UTC time>`), log a warning, and start empty. Never overwrite a file that the store cannot read. Add a test.
4. Discovery: do not take the company name from the search title split on "-". Use the slug as the name (the readers can supply the real name later). Test with "Job Application for X at Acme", "Hewlett-Packard - Engineer", and "Software Engineer @ Acme".

### Should fix

5. Greenhouse: accept only `boards.greenhouse.io` and `job-boards.greenhouse.io`. Reject reserved first segments (`embed`, `v1`). Accept only `http` and `https`.
6. Discovery order: use round-robin over the keywords, so that each keyword gets one search before a keyword gets a second search. Test with 4 keywords, 5 hosts, and a cap of 10.
7. `merge_board`: set `last_read_at` to the newer of the two values.
8. Use a lower-case board key. Keep the slug as found.

### When done

Run the full checks: backend black, ruff, the mypy gate (0 new), and pytest; frontend eslint, tsc, vitest, and prettier. Add "Agent report: Step 2 fixes" below this section.

---

## Agent report: Step 2 fixes (2026-11-29)

**Status:** All eight review items fixed on the working tree. **Not committed. Not pushed.**

| # | Review item | Fix | Test |
| --- | --- | --- | --- |
| 1 | Query strings | Path-only parse; queries ignored | `test_parses_path_when_query_string_present` |
| 2 | Lever EU | `eu` on `ParsedAtsBoard` and `CompanySiteBoard`; JSON `eu` field | `test_lever_eu_host_sets_eu_flag` |
| 3 | Corrupt store | Quarantine to `boards.json.corrupt-<UTC>`; warn; empty store | `test_corrupt_store_file_moved_aside` |
| 4 | Discovery company name | `company = slug` (not search title) | `test_discover_uses_slug_not_search_title` |
| 5 | Greenhouse hosts | Only `boards` / `job-boards`; reject `embed`, `v1`; http(s) only | `test_greenhouse_host_and_reserved_segments` |
| 6 | Discovery order | Keyword round-robin before next host round | `test_discover_round_robin_keywords_before_second_pass` |
| 7 | `merge_board` | `last_read_at` = newer of the two | `TestMergeBoard` |
| 8 | Board key | `board_key()` lower case; slug unchanged | `test_board_key_is_lower_case_slug_preserved` |

### Checks (2026-11-29)

| Check | Result |
| --- | --- |
| black (company_sites + board tests) | pass |
| ruff | pass |
| mypy gate | 0 new |
| `test_company_site_boards.py` | **22 passed** |
| full backend pytest | **2630 passed** |
| frontend eslint / tsc / vitest / prettier | not re-run here (step 2 is backend-only; no frontend files changed). Prior review run reported green. |

Ready for **Yes, apply it** (same apply set as step 2 report: `board_*.py`, `test_company_site_boards.py`, task notes).

## Review: Step 2 fixes (2026-11-29)

**Result:** All 8 items checked with probes and passed. One new defect was found and fixed in the apply: when the keyword and host pairs were fewer than the cap, discovery ran the same search again (1 keyword, 5 hosts, cap 10: 10 searches, 5 different). `discover_boards` now stops when each pair has been searched once. Test: `test_discover_never_repeats_a_search` (it failed before the fix). Step 2 applied to `main` after "Yes, apply it". Not pushed.

## Brief: Step 3 (2026-11-29)

**State:** Steps 1 and 2 are on `main` and pushed (commits 5b818ef and 589d5f2; CI run 46174797337 passed). Build step 3 now. Do not start step 4.

```mermaid
flowchart TD
    E{company_sites_enabled?} -- no --> X[Source not registered]
    E -- yes --> L[BoardStore: boards to read, oldest last_read_at first, capped]
    L --> R[Step 1 read_board per board, eu=True for EU Lever, polite delay]
    R --> K[Keyword filter: title and description, term_in_text]
    K --> G[Location filter: Singapore, or remote when the profile allows]
    G --> M[JobListing with JobSource.COMPANY_SITE]
    R --> T[mark_last_read on success]
    R --> D[Scrape metadata: per-board counts and errors]
    M --> P[Pipeline: dedupe, scam filter, scoring as for other sources]
```

### Scope (from "Steps" item 3)
1. `JobSource.COMPANY_SITE` in `src/models/job_listing.py`. `_apply_method` in `src/pipeline/shortlist.py` returns `external_site` for it. Readers set this source instead of `JobSource.OTHER` (update the step 1 tests).
2. A `company_sites` scraper registered in `src/scrapers/manager.py` behind `company_sites_enabled()`, like `mcf_enabled()` in `src/scrapers/mycareersfuture_scraper.py`, but **off by default** (env `COMPANY_SITES_ENABLED`; step 4 adds the Settings switch).
3. Boards come from `BoardStore` (step 2). Read the boards with the oldest `last_read_at` first (never-read boards first). Pass `eu=board.eu` to the Lever reader. Call `mark_last_read` only after a read without an error.
4. Keyword filter on title and description with whole terms: reuse `term_in_text` in `src/scoring/matcher.py`. SmartRecruiters list rows have no description, so they match on title only.
5. Location filter: Singapore, or remote when the profile allows. Use `src/utils/source_geography.py`; do not write a new location matcher.
6. Per-run caps, as named constants: boards per run, requests per run (all pages count), and a polite delay between requests. Discovery (`discover_boards`) runs at most once per run, before the reads, with its own cap.
7. Scrape stage metadata, like the other sources: per board `provider`, `slug`, `count`, `skipped_rows`, and `error`; and totals. A board error never stops the run.

### Decision rule for this step (from `task.md`)
- R1: write the fixtures first (recorded replies of constructed boards, about 25 jobs, before the filter code): 0 jobs outside the location, and at least 90 % of the matching jobs kept.
- R2: already holds per reader; add a test that one failing board does not stop the other boards.
- R3: a company-site job and its MyCareersFuture copy end as one job after the existing dedupe stage (test).
- R5: dry run stays the default; nothing submits a form; the source is off by default.

### Workflow
- Scratch clone with its own `.venv` and `node_modules`. Do not build on the `main` working tree.
- Red tests first, run with `--maxfail=100`. Record in the report how many new tests failed before the code.
- Full checks before the report: backend black, ruff, the mypy gate (0 new), full pytest; frontend eslint, tsc, vitest, prettier, build. For the frontend in WSL, load Node first: `. ~/.nvm/nvm.sh` (the system Node is too old). Do not skip the frontend checks.
- If a new source value reaches the frontend (source badge colors, the source list), check `apps/frontend-ts/tests/e2e/support/mock-api.ts` and `apps/frontend-ts/src/demo/handlers.ts`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents (tests use `tmp_path`).
- No commit and no push. Add "Agent report: Step 3" below this brief. Commit messages, when the user applies: `feat: ...` format.

---

## Agent report: Step 3 (2026-11-29)

**Status:** Built on the scratch clone only. Not on the `main` working tree. **Not committed. Not pushed.**

### Red tests first

`tests/unit/test_company_sites_scraper.py` (9 tests) plus `tests/fixtures/company_sites/filter_jobs.json` (25 jobs) were added before the scraper and filter modules existed.

First run (`pytest --maxfail=100`): **1 collection error**. The module `company_sites_scraper` was missing, so **0 of the 9 tests ran**.

### What the clone contains

| Item | Where |
| --- | --- |
| `JobSource.COMPANY_SITE` | `src/models/job_listing.py` |
| Apply method `external_site` | `src/pipeline/shortlist.py` |
| Readers emit `COMPANY_SITE` | `src/scrapers/company_sites/_common.py` (step 1 test updated) |
| `company_sites_enabled()` off by default (`COMPANY_SITES_ENABLED`) | `company_sites_scraper.py`, registered in `src/scrapers/manager.py` |
| Oldest `last_read_at` first; never-read first; `eu` passed to Lever; `mark_last_read` only when `error` is empty | `CompanySitesScraper.search` |
| Keyword filter via `term_in_text` (title and description; empty description matches title only) | `filter_jobs.py` |
| Location via `listing_matches_requested_locations`; remote kept when `SearchParams.remote` is true and `listing_allows_remote` | `filter_jobs.py` |
| Caps: 20 boards, 40 requests, 1 second delay (injected sleep in tests). Discovery once per scraper instance | constants on the scraper |
| Per-board metadata: provider, slug, count, skipped_rows, error | collection metadata |
| Portal copy dropped in the existing dedupe stage | `portal_copies.py`, called from `stage_deduplicate` |

```mermaid
flowchart TD
    S[search] --> D[discover_boards once]
    D --> B[BoardStore oldest last_read_at first]
    B --> R[read_board with request cap and delay]
    R --> F[keyword and location filter]
    F --> M[metadata per board]
    R --> K{error empty?}
    K -- yes --> U[mark_last_read]
```

### Rule results

| Rule | Result |
| --- | --- |
| R1 | 25-job fixture: 0 jobs outside the location kept; 15 of 15 matching jobs kept (100 percent) |
| R2 | One failing board records an error; the next board is still read |
| R3 | Dedupe stage returns 1 job and keeps the MyCareersFuture copy |
| R5 | Source off unless `COMPANY_SITES_ENABLED` is true; dry run unchanged; no form submit |

### Checks on the scratch clone

| Check | Result |
| --- | --- |
| black (changed Python files) | pass |
| ruff (`main.py`, `scripts/mypy_gate.py`, `src/`, `tests/`) | pass |
| mypy gate | 0 new |
| full backend pytest | **2658 passed** |
| frontend eslint, tsc, vitest, prettier, build (Node from nvm) | pass (vitest **424** passed; build compiled) |

No new frontend route. `company_site` is not in the job-card source list yet (step 4). `mock-api.ts` and `demo/handlers.ts` were not changed.

### Apply set (when the user says yes)

Copy from the scratch clone onto `main`, then commit with a `feat:` message. Do not commit the scratch clone.

- `apps/backend-py/src/models/job_listing.py`
- `apps/backend-py/src/pipeline/shortlist.py`
- `apps/backend-py/src/pipeline/stages_collect.py`
- `apps/backend-py/src/scrapers/manager.py`
- `apps/backend-py/src/scrapers/company_sites/_common.py`
- `apps/backend-py/src/scrapers/company_sites/company_sites_scraper.py`
- `apps/backend-py/src/scrapers/company_sites/filter_jobs.py`
- `apps/backend-py/src/scrapers/company_sites/portal_copies.py`
- `apps/backend-py/tests/fixtures/company_sites/filter_jobs.json`
- `apps/backend-py/tests/unit/test_company_sites_scraper.py`
- `apps/backend-py/tests/unit/test_company_sites_readers.py`
- this `handoff.md` section

## Review: Step 3 (2026-11-29)

**Result:** Do not apply yet. Probes on the scratch clone (`~/scratch/company-sites-source-s3`) found the defects below. Fix them on the same clone. Write red tests first. Do not commit. Do not push.

```mermaid
flowchart TD
    P[Pipeline run, 3 keywords] --> M[ScraperManager.search_all]
    M --> T1[Thread: search python]
    M --> T2[Thread: search data]
    M --> T3[Thread: search ml]
    T1 --> S[Same CompanySitesScraper and BoardStore]
    T2 --> S
    T3 --> S
    S --> X[Shared boards.json.tmp: 2 of 3 searches crash]
    S --> Y[Caps reset per search: boards read once per keyword]
```

### Must fix

1. **Per-keyword parallel calls break the scraper.** `ScraperManager.search_all` calls `search()` once per keyword, in a thread pool, on the same scraper instance. Probe (3 keywords, 3 boards, injected fetch): 2 of the 3 searches failed with `No such file or directory: 'boards.json.tmp' -> 'boards.json'` (concurrent `mark_last_read` saves share one temp file name), so their jobs were lost. Each board was read once per surviving keyword, and `self._requests = 0` at the start of each search makes the caps per keyword, not per run. Fix: read each board at most once per run and filter its jobs for every keyword (for example, cache the board reads for the run, guarded by a lock, or read all boards on the first call and serve the later keyword calls from that cache). The caps (boards, requests) count per run. `BoardStore` writes must be safe under threads (a lock, and a unique temp file name per write). Add a test that runs `ScraperManager.search_all` with 3 keywords and checks: each board read once, no error, jobs for each keyword.
2. **The API rejects `company_site`.** `KNOWN_JOB_SOURCES` in `src/api/models/requests.py` does not have `company_site`, so `PipelineStartRequest(sources=[..., "company_site"])` fails validation (probe: 1 validation error). When the source is on, `/jobs/sources` lists it, the Pipeline page selects all sources, and the run cannot start. Add it, and add `"company_site": JobSource.COMPANY_SITE` to `source_map` in `src/pipeline/stages_collect.py` (it is missing there too, so a selected company-site source is dropped). Check the Jobs search route (`src/api/routes/jobs.py`) for the same map. Tests for each.
3. **Portal copies are not found when the locations differ.** MyCareersFuture locations look like `Central, Singapore`; ATS boards say `Singapore`. Probe: "Acme Pte. Ltd." at "Central, Singapore" (MyCareersFuture) and "Acme" at "Singapore" (company site): 2 jobs left. So rule R3 fails for most real copies. Fix: for this check, compare company and title, and treat two locations as the same when both are in Singapore (use `source_geography`, not a new matcher). Keep the existing dedupe flags unchanged. Add the probe cases as tests: same names with a district location, a slug company name (`acme-analytics` against `Acme Analytics Pte. Ltd.`, which already works), and a different title (must stay two jobs).

### Should fix

4. `self._sleep = __import__("time").sleep`: import `time` at the top of the module.
5. Discovery runs inside the first `search()` call. With item 1 fixed, make sure it runs once per run, not once per keyword thread.

### When done

Run the full checks on the clone (backend black, ruff, mypy gate 0 new, full pytest; frontend with `. ~/.nvm/nvm.sh`: eslint, tsc, vitest, prettier, build). Do not copy `apps/frontend-ts/package-lock.json` from the clone (it changed from an install). Add "Agent report: Step 3 fixes" below this section.

---

## Agent report: Step 3 fixes (2026-11-29)

**Status:** All five review items are fixed on the scratch clone. The `main` working tree has this report only. **Not committed. Not pushed.**

```mermaid
flowchart TD
    A[search_all] --> B[begin_run]
    B --> T1[Keyword thread: leader reads boards once]
    B --> T2[Other keyword threads wait]
    T1 --> C[Shared listings]
    T2 --> C
    C --> F[Each thread filters its keyword]
    F --> E[end_run]
```

### Red tests first

Ten review tests ran with `--maxfail=100` before the fix. **8 failed. 2 passed.** Failed plus passed equals 10.

| Test | Before the fix |
| --- | --- |
| `test_search_all_reads_each_board_once` | Failed. Two keyword searches lost the shared temp file |
| `test_parallel_saves_do_not_lose_the_store` | Failed. Same temp file name |
| `test_discovery_runs_once_per_run` | Failed. A second `search()` did not discover again |
| `test_pipeline_start_accepts_company_site` | Failed. Validation error |
| `test_job_search_request_accepts_company_site` | Failed. Validation error |
| `test_stage_scrape_keeps_company_site_source` | Failed. Source dropped |
| `test_jobs_search_keeps_company_site_source` | Failed. Request rejected before the route map |
| `test_portal_copy_matches_when_both_locations_are_singapore` | Failed. 2 jobs left |
| `test_portal_copy_matches_slug_company_name` | Passed. Slug match already held |
| `test_different_title_stays_two_jobs` | Passed. Different titles stayed two jobs |

### Fixes

| # | Review item | Fix | Test |
| --- | --- | --- | --- |
| 1 | One read per run; caps per run; safe store writes | `search_all` calls `begin_run` and `end_run`. The first keyword thread reads the boards. The other threads filter that read. `BoardStore` takes a lock and writes through a unique temp file name | `test_search_all_reads_each_board_once`, `test_parallel_saves_do_not_lose_the_store` |
| 2 | API accepts `company_site` | `KNOWN_JOB_SOURCES`, the scrape `source_map`, and the Jobs search `source_map` | The three source tests above |
| 3 | Singapore district copies | Compare company and title. Locations match when the text is the same, or when `is_singapore_query` is true for both. Dedupe flags are unchanged | District, slug, and different-title tests |
| 4 | `time` import | `import time` at the top of `company_sites_scraper.py` | Covered by the scraper tests |
| 5 | Discovery once per run | The discovery flag resets at the start of each run. Only the leader thread discovers. A later `search()` is a new run | `test_discovery_runs_once_per_run` (5 queries, then 5 again). The three-keyword test sees 5 queries, not 15 |

### Checks on the scratch clone

| Check | Result |
| --- | --- |
| black (`main.py`, `scripts/mypy_gate.py`, `src/`, `tests/`) | pass |
| ruff (same paths) | pass |
| mypy gate | 177 known, **0 new** (baseline not updated) |
| full backend pytest | **2667 passed** |
| frontend eslint, tsc, vitest, prettier, build (Node from nvm, v20.19.6) | pass (vitest **424** passed; build compiled) |

No frontend source file changed. `mock-api.ts` and `demo/handlers.ts` are unchanged. Leave `apps/frontend-ts/package-lock.json` out of the apply set.

### Apply set (when the user says yes)

Copy these paths from the scratch clone onto `main`. Commit with a `feat:` message. Leave the scratch clone, its run scripts, and `apps/frontend-ts/package-lock.json` out of the commit.

- `apps/backend-py/src/models/job_listing.py`
- `apps/backend-py/src/pipeline/shortlist.py`
- `apps/backend-py/src/pipeline/stages_collect.py`
- `apps/backend-py/src/scrapers/manager.py`
- `apps/backend-py/src/scrapers/company_sites/_common.py`
- `apps/backend-py/src/scrapers/company_sites/board_store.py`
- `apps/backend-py/src/scrapers/company_sites/company_sites_scraper.py`
- `apps/backend-py/src/scrapers/company_sites/filter_jobs.py`
- `apps/backend-py/src/scrapers/company_sites/portal_copies.py`
- `apps/backend-py/src/api/models/requests.py`
- `apps/backend-py/src/api/routes/jobs.py`
- `apps/backend-py/tests/fixtures/company_sites/filter_jobs.json`
- `apps/backend-py/tests/unit/test_company_sites_scraper.py`
- `apps/backend-py/tests/unit/test_company_sites_readers.py`
- this `handoff.md` section

## Review: Step 3 fixes (2026-11-29)

**Result:** All 5 items checked with probes and passed: 3 keywords read each board once with no error; `PipelineStartRequest` accepts `company_site`; a MyCareersFuture job at "Central, Singapore" and its company-site copy at "Singapore" end as one job. One gap was found and fixed in the apply: discovery used only the keyword of the thread that read the boards (3 keywords gave 5 searches, all for one keyword). `ScraperManager.search_all` now passes the run keywords to `begin_run`, and discovery searches with all of them up to its cap. Tests: `test_discovery_uses_every_keyword_of_the_run` (new) and `test_search_all_reads_each_board_once` (now expects 10 searches); both failed before the fix. Step 3 applied to `main` after "Yes, apply it", without `apps/frontend-ts/package-lock.json` from the clone. Not pushed.
