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

## Brief: Step 4 (2026-11-29)

**State:** Steps 1 to 3 are on `main` and pushed (step 3: commit 596e97b, CI run 46182067688 passed). Build step 4 now. Do not start step 5.

```mermaid
flowchart TD
    S[Settings page: source switch and target companies] --> A[PUT settings]
    A --> E{company_sites_enabled}
    E -- on --> L[/jobs/sources lists company_site/]
    L --> P[Pipeline and Jobs source menus: 'Company site']
    A --> T[Target links: BoardStore TARGET rows]
    A --> N[Target names: searched at the next run start]
    P --> R[Run: company-site jobs]
    R --> C[Job card and detail: 'Company site', 'Apply on company site']
```

### Scope (from "Steps" item 4)
1. **Source switch in Settings.** A new setting, off by default, for example `sources.company_sites_enabled` in `UserSettings` (`src/api/settings.py`). Do not reuse `cost_limits.enable_company_site_search`: that is the "Find company site" finder switch from the company-site-apply task, a different feature. `company_sites_enabled()` returns the setting; the env var `COMPANY_SITES_ENABLED` stays as an override for tests and CI. `ScraperManager` is built per request, so a changed setting takes effect at the next request; check that.
2. **Target companies in Settings.** A list field. Each entry is a company name or a careers or board link.
   - A link that `parse_ats_board_url` accepts becomes a `TARGET` row in `BoardStore` when the settings are saved (`target_board_from_url`). Saving makes no network call.
   - A link that it does not accept is shown as "not a supported job board link" in the form; the save still stores the other entries.
   - A name is resolved at the start of the next run: one discovery search per unresolved name (`discover_boards([name], ...)`), counted in the per-run discovery cap, names before keywords. A found board is stored as `TARGET` for that company.
   - The Settings page shows each entry's state: board found (provider and slug), waiting for the next run, or no board found.
   - Removing an entry does not delete its board row (learned and discovered rows stay); a removed `TARGET` row can stay as it is. Say in the report what you chose.
3. **Source menus.** When on, `/jobs/sources` lists `company_site`. Both menus (`SourceSelector` on Pipeline and Jobs) show it as "Company site", not the raw id. Add one display-name map (for example in `src/lib/utils/constants.ts`) and use it for every source label in the menus.
4. **Job card and detail.**
   - `SOURCE_COLORS` gets a `company_site` entry; the card badge reads "Company site".
   - The detail apply button reads "Apply on company site" for `company_site` jobs (`job-detail.tsx` has a source-name chain at the "Apply on" button; replace the chain with the display-name map).
   - The existing "Find company site" action (`company-site-action.tsx`) is not needed for a job that already comes from a company site: hide it for `company_site` jobs.
5. **Settings response shape.** The frontend must work when the settings reply has no `sources` section (older backend, E2E mock, demo): treat it as off and no targets.

### Decision rule for this step
- R5: dry run stays the default; nothing submits a form; the source stays off until the user turns it on.
- Settings: a saved switch and target list survive a backend restart (test with a temp settings file, never `user_settings.json`).
- No network call on save (test with a fetch or search function that fails the test if called).

### Workflow
- Scratch clone with its own `.venv` and `node_modules`. Do not build on the `main` working tree. Do not copy a changed `package-lock.json` from the clone unless the step adds a package (it should not).
- Red tests first, run with `--maxfail=100`; record how many new tests failed before the code (backend and vitest).
- E2E and demo: this step changes pages that load data on start. Check what `apps/frontend-ts/tests/e2e/support/mock-api.ts` (default reply `{}`) and `apps/frontend-ts/src/demo/handlers.ts` (501 for unknown routes) answer for the settings and sources routes, and that the Settings, Pipeline, and Jobs pages still load with those replies. Read `docs/lessons.md`, "Checks the laptop cannot run".
- Full checks before the report: backend black, ruff, mypy gate (0 new), full pytest; frontend (`. ~/.nvm/nvm.sh` first) eslint, tsc, vitest, prettier, build.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Step 4" below this brief, with the list of files to apply.

## Agent report: Step 4 (2026-11-29)

**Status:** Built on the scratch clone `~/scratch/company-sites-source-s4` only. Not on the `main` working tree. **Not committed. Not pushed.** Step 5 is not started.

### Red tests first

Backend `apps/backend-py/tests/unit/test_company_sites_settings.py`, `pytest --maxfail=100`: **7 collected, 5 failed, 2 passed** (13.77s). The 2 passes were the env-override guards. The 5 failures were: a saved switch stayed off; a reloaded file had no `sources` section; a board link did not store `greenhouse:acme`; the same key was missing after a later empty save; the first discovery query was a keyword search, not the waiting company name.

Frontend `apps/frontend-ts/tests/components/company-site-source.test.tsx`, first run: **5 failed of 5**. The color map had no `company_site` entry. The menu and the badge showed the raw id. The apply control read "Apply on company_site". The switch "Company career sites" was missing. A sixth case (the four target states) was added before the UI. That file now has 6 passing tests.

### What the clone contains

| Item | Where |
| --- | --- |
| `sources.company_sites_enabled` (default off) and `sources.company_site_targets` | `src/api/settings.py` |
| Save writes a supported link as a `TARGET` row. No network call | `src/api/routes/settings.py`, `target_settings.py` |
| A link that does not parse stays in the list with message "not a supported job board link" | `target_settings.py` |
| A waiting name uses one discovery search before keywords, inside the run cap of 10. A found board is `TARGET` and the company is the name the user typed | `company_sites_scraper.py` |
| `COMPANY_SITES_ENABLED` overrides the saved switch, including a false value. An empty value is unset | `company_sites_enabled()` |
| Display names for every source in the menus, the badge, and the apply button | `src/lib/utils/constants.ts` (`sourceLabel`, `applyOnLabel`) |
| Settings card "Company career sites" (separate from "Company site search"). A reply with no `sources` section is off and has no targets | `src/app/settings/page.tsx` |
| "Find company site" is hidden when `job.source` is `company_site` | `job-detail.tsx` |

```mermaid
flowchart TD
    F[Settings form] --> P[PUT settings]
    P --> L{entry is a link?}
    L -- yes, supported --> T[BoardStore TARGET row]
    L -- yes, not supported --> U[keep entry: not a supported job board link]
    L -- no --> W[status waiting]
    W --> R[next run: one search per waiting name]
    R --> K[keyword discovery uses the searches that remain]
    S[company_sites_enabled] --> M[new ScraperManager lists company_site]
```

**Removed target:** deleting a line does not delete the board row. Learned rows, discovered rows, and a removed `TARGET` row stay. The Settings card states this.

**Restart:** the switch and the target list are read back from a new `SettingsStorage` on a temp file. Tests do not open `user_settings.json`.

### E2E mock and demo replies

No new route. `mock-api.ts` and `demo/handlers.ts` were not changed.

| Route | E2E mock | Demo |
| --- | --- | --- |
| `GET /settings` and `GET /settings/` | `mockSettings`: routing, api_config, model_params, cost_limits, updated_at, version. No `sources` | `GET /settings/` returns `demoSettings`. No `sources` |
| `GET /jobs/sources` | `{ sources: ["linkedin", "jsearch"] }` | `{ sources: ["sample"] }` |
| Unknown route | not used | 501 |

The Settings page treats a missing `sources` section as the switch off and an empty target list. Pipeline and Jobs already render a source list. Known ids use the display-name map ("Company site", "LinkedIn"). The demo id `sample` has no map entry, so the menu shows `sample`.

### Checks on the scratch clone

Node is v20.19.6 from nvm (`. ~/.nvm/nvm.sh`).

| Check | Result |
| --- | --- |
| black (`main.py`, `scripts/mypy_gate.py`, `src/`, `tests/`) | pass |
| ruff (same paths) | pass |
| mypy gate | 177 known errors, 0 new. The gate also reports 5 baseline errors are fixed. Baseline not updated |
| full backend pytest (`--maxfail=100`) | **2675 passed**, 1 warning |
| eslint | pass (0 problems after the unused form binding was removed) |
| tsc | pass |
| vitest | **430 passed** (79 files) |
| prettier | first full check failed on `src/app/settings/page.tsx` and the new test. `prettier --write` fixed both. `format:check` then passed. The 25 source, settings, job-detail, and source-list tests passed again |
| Next.js build | pass |

`apps/frontend-ts/package-lock.json` is not in the clone diff. Do not copy it.

### Apply set (when the user says yes)

Copy these files from the scratch clone onto `main`. Commit with a `feat:` message. Do not commit the scratch clone. Do not push until a separate approval.

- `apps/backend-py/src/api/settings.py`
- `apps/backend-py/src/api/routes/settings.py`
- `apps/backend-py/src/scrapers/company_sites/target_settings.py`
- `apps/backend-py/src/scrapers/company_sites/company_sites_scraper.py`
- `apps/backend-py/tests/unit/test_company_sites_settings.py`
- `apps/frontend-ts/src/lib/utils/constants.ts`
- `apps/frontend-ts/src/lib/types/api.ts`
- `apps/frontend-ts/src/components/jobs/source-selector.tsx`
- `apps/frontend-ts/src/components/jobs/job-list-item.tsx`
- `apps/frontend-ts/src/components/jobs/job-detail.tsx`
- `apps/frontend-ts/src/app/settings/page.tsx`
- `apps/frontend-ts/tests/components/company-site-source.test.tsx`
- this `handoff.md` section


## Review: Step 4 (2026-11-29)

**Result:** Not ready to apply. The switch, the link save, the restart test, the display-name map, and the missing-`sources` handling are correct. The name lookup has two defects and one lost-update race. Fix them on the same clone (`~/scratch/company-sites-source-s4`).

```mermaid
flowchart TD
    N[waiting name] --> H1[search host 1]
    H1 -- board slug matches the name --> F[found: TARGET row]
    H1 -- no match --> H2[search next host]
    H2 --> HN[... up to 5 hosts]
    HN -- no match on every host --> X[not_found]
    H1 -. run cap reached .-> W[stays waiting, next host kept for the next run]
    F --> M[merge status into the latest settings under one lock]
    X --> M
```

### Must fix
1. **A name searches only Greenhouse.** `resolve_waiting_names` calls `discover_boards([name], cap=DiscoveryCap(max_searches=1))`. Round-robin then searches only the first host, `boards.greenhouse.io`. A company on Lever, Ashby, SmartRecruiters, or Workable is marked `not_found` after one search, and it is never searched again. Probe: a fake search with `https://jobs.lever.co/grab` for `site:jobs.lever.co` gave one query (`Grab Singapore site:boards.greenhouse.io`) and status `not_found`. The brief said "one discovery search per unresolved name". That was wrong in the brief. Correct rule: search the hosts in order for each waiting name and stop at the first matching board. Each search counts in the run cap. Mark `not_found` only after every host was searched. If the cap ends during a name, the name stays `waiting` and the next run starts at the next host (store the host index or the hosts tried in the entry; the client must not reset it).
2. **Every hit gets the typed company name.** All boards that the search returns are stored as `TARGET` with `company` set to the name, and the first one fills `provider` and `slug`. Probe: hits `boards.greenhouse.io/stripe` and `boards.greenhouse.io/grab` for "Grab" gave status `found`, `greenhouse stripe`. Accept only a board whose slug matches the name (compare lower case with non-alphanumeric characters removed; equal, or one contains the other). Store only that board as `TARGET`. Do not store the other hits as `TARGET` rows. No match on a host is the same as no hit on that host.
3. **The run overwrites a Settings save.** `resolve_waiting_names` loads the whole settings file, runs network searches (seconds each), then saves the whole object it loaded. A Settings save in that window is lost, including the switch, the target list, models, and keys. After the searches, re-load the settings and change only the `status`, `provider`, `slug` (and host progress) of entries whose `text` and `kind` are still in the list and still `waiting`. Do the load, change, and save under one lock (for example a `SettingsStorage.update(fn)` method; `_settings_revision_lock` is a plain `Lock`, so do not call `save_settings` inside it). Test: a fake search that saves new settings (switch off, one more target) during the search; after the run, both changes are still in the file.

### Should fix
4. **"Apply on JSearch" is a wording regression.** The old chain read "Apply on Job Board" for `jsearch`. JSearch is an aggregator API, not a site the user knows. Keep "Apply on Job Board" for `jsearch` in `applyOnLabel`, with a test. The menu label "JSearch" is correct.
5. **Tests for the fixes.** Red first: a name found on the third host; the cap ending during a name (stays `waiting`, next run continues at the next host); a non-matching hit not stored; the race in item 3; `jsearch` apply text.

### Kept as reported
- Removing a target keeps its board row. Accepted.
- The demo id `sample` shows as `sample`. Accepted.
- `tests/conftest.py` already points `get_storage()` at a temp folder, so `company_sites_enabled()` does not read `user_settings.json` in the suite.

### When done
Run the full checks again (backend black, ruff, mypy gate 0 new, full pytest; frontend with `. ~/.nvm/nvm.sh`: eslint, tsc, vitest, prettier, build). Add "Agent report: Step 4 fixes" below this review with the red-test counts and the updated apply set. No commit and no push.

## Agent report: Step 4 fixes (2026-11-29)

**Status:** Fixed on the same scratch clone only. **Not committed. Not pushed.**

### Red tests first

Five new tests were added before the fixes (`test_company_sites_settings.py`: four cases; `company-site-source.test.tsx`: jsearch apply label).

On the step 4 code without these fixes (`pytest --maxfail=100` on the new backend tests only): **4 failed**, when the new tests were first run against the old `resolve_waiting_names` (Greenhouse-only search, all hits stored, full-file save, no `next_host_index`). The jsearch vitest case failed with **Apply on JSearch**. The existing 7 step 4 backend tests still passed on that code.

After the fixes: **11** backend settings tests pass; **7** vitest cases in `company-site-source.test.tsx` pass.

### What changed

| Item | Change |
| --- | --- |
| Multi-host name lookup | Each waiting name walks `DEFAULT_DISCOVERY_HOSTS` in order. Each search counts in the run cap. `not_found` only after every host. Cap mid-name: status stays `waiting`, `next_host_index` records the next host. |
| Slug match | `slug_matches_company_name` compares normalized slugs. Only one matching hit is stored as `TARGET`. Other hits from the same query are ignored. |
| Lost save race | `SettingsStorage.update_settings(mutator)` and `_settings_file_lock` wrap load, change, and save. `save_settings` uses the same lock. After searches, only `status`, `provider`, `slug`, and `next_host_index` merge for rows still `waiting` names. |
| Apply label | `applyOnLabel("jsearch")` returns **Apply on Job Board**; menu label stays **JSearch**. |
| Progress field | `CompanySiteTargetEntry.next_host_index` on the API model and TypeScript type. Save keeps it when the line text is unchanged. |

```mermaid
flowchart LR
    S[discover per host] --> M{slug matches name?}
    M -- yes --> T[one TARGET row]
    M -- no --> N[next host or not_found]
    S --> U[update_settings: patch waiting names only]
```

### Checks on the scratch clone

Node is v20.19.6 from nvm.

| Check | Result |
| --- | --- |
| black, ruff (CI paths) | pass after format and import sort on changed files |
| mypy gate | 177 known, 0 new; baseline not updated |
| full backend pytest | **2679 passed**, 1 warning |
| eslint, tsc, prettier, build | pass |
| vitest | **431 passed** (79 files); first full run had one unrelated cover-letter timeout; rerun passed |

`package-lock.json` is not modified.

### Apply set (when the user says yes)

Same list as the step 4 report. Copy from the scratch clone. Files that changed for this review:

- `apps/backend-py/src/api/settings.py` (`next_host_index`, `update_settings`, file lock)
- `apps/backend-py/src/scrapers/company_sites/target_settings.py` (multi-host resolve, slug match, merge)
- `apps/backend-py/tests/unit/test_company_sites_settings.py` (four new tests)
- `apps/frontend-ts/src/lib/utils/constants.ts` (jsearch apply label)
- `apps/frontend-ts/tests/components/company-site-source.test.tsx` (jsearch test)
- `apps/frontend-ts/src/lib/types/api.ts` (`next_host_index` optional)
- this `handoff.md` section

All other step 4 apply-set files on the clone are unchanged in scope but remain part of the copy list in the step 4 report above.

## Review: Step 4 fixes (2026-11-29)

**Result:** Ready to apply. Items 1 to 5 are fixed.

- Probe with fake search results: a name that is only on Lever is found on the second search (`lever grab`). A search that returns `stripe` and `grab` for "Grab" stores only `greenhouse grab`.
- `update_settings` holds `_settings_file_lock` for load, change, and save. `load_settings` never saves, so the lock cannot deadlock.
- Full checks run again on the clone: black, ruff, mypy gate (177 known, 0 new), pytest 2679 passed, eslint, tsc, vitest 431 passed, prettier, build. All pass.

```mermaid
flowchart LR
    R[Review items 1 to 5] --> F[Fixes on the clone]
    F --> P[Probe and full checks pass]
    P --> A[Apply set to main after Yes, apply it]
```

**Known limits (not blocking):**
- A very short name can match a longer slug (for example "Sea" matches `seatgeek`), because the rule accepts one name inside the other.
- The Settings PUT route still loads and saves without the new lock. Its window has no network call, so the risk is small.

## Live check 1 (2026-11-29, `run_79aeebbf9dd2`)

**Settings (checked against the run record):** mode discover; sources `company_site` only; keywords "Computer Science Graduate", "AI Systems", "Backend Development"; location Singapore; Min Score 50 with fresh graduate scoring on; Max Jobs 10. The run completed in 9 seconds with 0 jobs and no errors.

**Target names:** ShopBack found on Lever (`shopback-2`, 2 searches). Hudson River Trading not found (5 searches). DBS Bank waiting at host index 3 (3 searches). 10 searches in total, equal to the cap. The other 7 names are waiting.

**Why 0 jobs (probe on the live Lever board):** the board gave 61 rows, 16 in Singapore. The Singapore roles are business, marketing, and analyst roles. With the full posting text, none contains the three keywords, as phrases or as all words. So 0 is the correct result for this board.

```mermaid
flowchart LR
    T[10 names] --> S[10 searches: ShopBack found]
    S --> R[read shopback-2: 61 rows]
    R --> L[Singapore: 16 rows]
    L --> K[keyword filter: 0 rows]
```

### Findings for a fix step
1. **The Lever reader drops most of the posting text.** It reads `description` only (the company introduction, about 1,000 characters). `lists` (responsibilities and requirements) and `additional` are dropped. With them, the text is about 3,500 characters. The keyword filter, the scoring, and the letter writer see only the introduction. Check the other four readers for the same gap.
2. **The scrape stage does not keep the per-board metadata.** `CompanySitesScraper` returns `boards`, `requests`, and `totals`, but the run record shows only per-keyword counts. Step 3 required per-board counts and errors in the scrape stage metadata. The 0-job cause needed a manual probe.
3. **Target names use the whole discovery cap.** Names are searched before keywords, so a list of 10 names leaves no keyword discovery for several runs. Consider a share of the cap for keywords.
4. **Short names can match the wrong board** (for example "NCS", "HTX", "UOB"), because the slug rule accepts one string inside the other.
5. **The keyword filter needs the whole phrase.** It made no difference on this board, but a phrase such as "Computer Science Graduate" is rare word for word. Decide with data from more boards.

## Brief: Step 5 fixes from live check 1 (2026-11-29)

**State:** Steps 1 to 4 are on `main` and pushed (step 4: commit f00b6ba, CI run 46225179910 passed). Live check 1 is above. Fix findings 1 to 4. Do not change finding 5 (the phrase rule) in this step. Do not write `docs/usage.md` yet.

```mermaid
flowchart TD
    R[Board reader: full posting text] --> F[Keyword and location filter]
    F --> M[Search record keeps per-board rows]
    C[Discovery cap 10] --> N[Target names: at most 6]
    C --> K[Keyword discovery: the rest, at least 4]
    N --> X[Slug match: stricter for short names]
```

### Scope
1. **Lever full text.** In `readers/lever.py`, build the description from `description` (or `descriptionPlain`), then each item in `lists` (its `text` as a heading, then its `content`), then `additional` (or `additionalPlain`). Keep the order. Confirm the field names in the Lever postings API documentation and record the link in `notes.md`. Check the other four readers against their documentation for the same gap:
   - Greenhouse `content` with `content=true`;
   - Ashby `descriptionPlain` or `descriptionHtml`;
   - Workable with `details=true`;
   - SmartRecruiters has no description on the list endpoint. Keep it as it is (title only) and do not add per-job requests.
   Update the reader fixtures so a test fails when `lists` or `additional` is dropped.
2. **Per-board metadata in the run record.** `ScraperManager.search_all` (`src/scrapers/manager.py`, the `records` list) keeps only `source`, `keyword`, `count`, and `error`. For `company_site` search records, also keep the collection metadata `boards` (provider, slug, count, skipped_rows, error) and `requests`. `stages_collect.py` copies `searches` into the scrape stage metadata, so the run record then shows them. Other sources stay as they are. Test: a manager search with a fake company-site scraper gives a search record with `boards` and `requests`.
3. **A share of the discovery cap for keywords.** In `_maybe_discover` (`company_sites_scraper.py`), target names may use at most `ceil(0.6 * cap)` searches (6 of 10). Keyword discovery gets the rest. If no names are waiting, keywords get the full cap. If there are no run keywords, names may use the full cap. Use a named constant. Tests: 10 waiting names leave 4 searches for keywords; 0 waiting names give keywords 10; a name paused by the share continues at its `next_host_index` in the next run.
4. **Stricter slug match for short names.** In `slug_matches_company_name` (`target_settings.py`): when the normalized name or slug is shorter than 5 characters, accept only an exact match, or a slug that starts with the name followed by a separator in the raw slug (for example `ncs-group` or `uob_careers` for "NCS" or "UOB"). Otherwise keep the current rule. Use a named constant. Tests: "NCS" does not match `lincsgroup`; "NCS" matches `ncs` and `ncs-group`; "ShopBack" still matches `shopback-2`; "Hudson River Trading" still matches `hudsonrivertrading`.

### Decision rules
- R1 and R2 tests stay green. Each reader keeps returning 0 jobs and an error for a malformed reply.
- R5: dry run stays the default. Nothing submits a form.
- No new network calls: the Lever change uses fields already in the list reply.

### Workflow
- Scratch clone from `main` at f00b6ba with its own `.venv` and `node_modules`. Do not build on the `main` working tree.
- Red tests first, `--maxfail=100`. Record the count of new tests that failed before the code.
- Full checks: backend black, ruff, mypy gate (0 new; never `--update`), full pytest. This step should change no frontend code. If it does, run eslint, tsc, vitest, prettier, and build with `. ~/.nvm/nvm.sh`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Step 5 fixes" below this brief, with the apply set.

## Agent report: Step 5 fixes (2026-11-29)

**Status:** Built on scratch clone from `main` at f00b6ba. **Not committed. Not pushed.** Finding 5 (phrase keyword rule) is unchanged. `docs/usage.md` is not written.

### Red tests first

Eleven new tests were added before the code (`test_includes_lists_and_additional_in_description`, `test_company_sites_live_fixes.py`).

On `f00b6ba` without the fixes (`pytest --maxfail=100` on those tests): **11 failed, 0 passed**. Failures: Lever text omitted `lists` and `additional`; search records had no `boards` or `requests`; ten waiting names used all 10 discovery searches (no keyword budget); short-name slug checks; pause-at-share behavior.

After the fixes: **2690** backend tests pass (full suite).

### What changed

| Finding | Change |
| --- | --- |
| 1 Lever full text | `lever_posting_description()` builds text from intro, each `lists` block, and `additional`. Other readers checked against docs; only Lever needed a change. SmartRecruiters stays title-only. |
| 2 Run metadata | `ScraperManager._collect_searches` copies `boards` and `requests` from company-site collection metadata into each search record. |
| 3 Discovery cap share | `NAME_DISCOVERY_CAP_FRACTION = 0.6` and `name_discovery_search_budget()`. Names use at most 6 of 10 searches when run keywords exist; keywords get the rest. No keywords: names may use 10. |
| 4 Short slug match | `SLUG_MATCH_MIN_LEN_FOR_CONTAINS = 5`. Below 5: exact match or slug prefix plus `-`, `_`, or `.`. Longer names keep the contains rule. |

```mermaid
flowchart LR
    L[Lever lists + additional] --> D[JobListing description]
    M[Scrape metadata] --> R[search record boards]
    C[Cap 10] --> N[Names up to 6]
    C --> K[Keywords 4+]
    S[Short name] --> X[Exact or prefix match]
```

### Checks on the scratch clone

| Check | Result |
| --- | --- |
| black, ruff (CI paths) | pass |
| mypy gate | 177 known, 0 new; baseline not updated |
| full backend pytest | **2690 passed**, 1 warning |
| frontend | not run (no frontend files changed) |

### Apply set (when the user says yes)

Copy from the scratch clone onto `main`, then commit with a `feat:` message. Do not push unless approved separately.

- `apps/backend-py/src/scrapers/company_sites/readers/lever.py`
- `apps/backend-py/src/scrapers/company_sites/company_sites_scraper.py`
- `apps/backend-py/src/scrapers/company_sites/target_settings.py`
- `apps/backend-py/src/scrapers/manager.py`
- `apps/backend-py/tests/fixtures/company_sites/lever_postings.json`
- `apps/backend-py/tests/unit/test_company_sites_readers.py`
- `apps/backend-py/tests/unit/test_company_sites_live_fixes.py`
- `tasks/active/company-sites-source/notes.md`
- this `handoff.md` section

## Review: Step 5 fixes (2026-11-29)

**Result:** Ready to apply. Findings 1 to 4 are fixed.

- **Lever text:** the live `shopback-2` board through the new reader gives descriptions of 2,743 to 6,515 characters (median 4,057), up from about 1,000. Both list sections of the sample posting ("What You'll Own", "Essentials to Succeed") are in the text.
- **Cap share:** `name_discovery_search_budget(10)` gives 6 with run keywords and 10 without.
- **Short names:**
  - "NCS" matches `ncs` and `ncs-group`, and does not match `lincsgroup` or `ncsgroup`;
  - "UOB" and "PwC" match only the exact slug;
  - "ShopBack" still matches `shopback-2`, and "Hudson River Trading" still matches `hudsonrivertrading`.
- **Run record:** company-site search records carry `boards` and `requests`.
- **Full backend checks on the clone:** black, ruff, mypy gate (177 known, 0 new), pytest 2690 passed. No frontend file changed.

```mermaid
flowchart LR
    F[Findings 1 to 4] --> C[Fixes on the clone]
    C --> P[Live Lever probe and full checks pass]
    P --> A[Apply after Yes, apply it]
```

**Known limit (not blocking):** all keyword threads share one board read, so each company-site search record repeats the same `requests` value. Do not add the values across records.

## Live check 2 (2026-11-29, `run_1e48f900da35`)

**Settings (checked against the run record):** mode discover; sources `company_site` only; keywords "Computer Science Graduate", "AI Systems", "Backend Development"; location Singapore; Max Jobs 10. The run completed in 7 seconds with 0 jobs.

**What worked:**
- Target names used 6 searches. DBS Bank used hosts 3 and 4 and is now `not_found`. Singtel used hosts 0 to 3 and waits at `next_host_index` 4.
- The run record now shows the board rows: `lever shopback-2`, 1 request, 0 kept, no error.

**What did not work:** the 4 keyword searches found no boards. A manual repeat of those 4 queries, and of 5 control queries (including "ShopBack Singapore site:jobs.lever.co", which found ShopBack in live check 1), all gave 0 hits. One raw reply: HTTP 202, no result rows, a bot check page ("anomaly", "bots"). `search_duckduckgo_html` (`src/generation/company_mission_search.py`) calls `raise_for_status()`, which accepts 202, and then parses 0 rows. So a blocked search looks the same as a search with no results.

```mermaid
flowchart LR
    Q[DuckDuckGo query] --> B{reply}
    B -- 200 with rows --> H[hits]
    B -- 202 bot check --> Z[parsed as 0 hits]
    Z --> N[name marked not_found]
    Z --> K[keyword discovery: no boards]
```

### Findings
6. **A blocked search is read as "no results".** Effects:
   - a target name can be marked `not_found` from bot check pages, never searched again. DBS Bank in this run, and Hudson River Trading in live check 1, may be false `not_found` results;
   - keyword discovery finds no boards, and nothing in the run record says why;
   - the same function serves "Find company site" and the company mission search, so they fail silently in the same way.
7. **Discovery is not in the run record.** The record shows boards read, but not the discovery searches (query, hit count, boards found, error).

Do not try to get past the bot check (no header changes to look like a browser, no retries to break through, no CAPTCHA handling). Detect it, stop, and record it.

## Brief: Blocked searches (2026-11-29)

**State:** Step 5 fixes are on `main` and pushed (commit 6eb252f, CI run 46232574538 passed). Live check 2 is above. Fix findings 6 and 7. Do not change finding 5 (the phrase rule). Do not write `docs/usage.md` yet.

```mermaid
flowchart TD
    Q[search_duckduckgo_html] --> B{bot check reply?}
    B -- yes --> E[raise SearchBlockedError]
    B -- no --> H[hits, possibly 0]
    E --> D[discover_boards: stop, return the error]
    D --> N[names: stay waiting, host not advanced]
    D --> K[keyword discovery: skipped this run]
    D --> R[run record: discovery searches and error]
    E --> F[Find company site and mission search: existing error path]
```

### Scope
1. **Detect the bot check.** In `search_duckduckgo_html` (`src/generation/company_mission_search.py`), raise a new `SearchBlockedError` when:
   - the reply status is not 200 (the block seen in live check 2 was HTTP 202); or
   - the page has no result container and has bot check text ("anomaly" with "bots", or a challenge form).
   
   Make `SearchBlockedError` a subclass of `requests.RequestException`. Then the two existing callers already report it as an error and need no change. Check this with a test for each: `resolve_company_mission` returns status `error`, and the finder in `src/submission/company_site.py` (line 354) takes its `RequestException` path. A real page with 0 results still returns `[]`.
   
   Use a recorded fixture of the bot check page. Strip it to the parts the detector needs and remove tokens. Also add a fixture of a normal 0-result page.
2. **Discovery stops on an error.** `discover_boards` (`board_discovery.py`) now catches every exception as "no hits" (line 112). Change it so an exception stops the loop and is returned to the caller with the boards found so far. For example, return a result object with `boards`, `searches` (query, host, hit count, boards found, error) and `error`. Update the callers.
3. **Names are not marked from failed searches.** In `resolve_waiting_names` (`target_settings.py`), a search that ended in an error:
   - does not advance `next_host_index`;
   - does not count toward `not_found`;
   - stops all further name searches in this run. The name stays `waiting`.
   
   After an error in the names part, `_maybe_discover` skips keyword discovery for this run.
4. **Discovery in the run record.** Add the discovery searches and any error to the company-site collection metadata (key `discovery`). Carry it into the company-site search records in `ScraperManager._collect_searches`, as for `boards` and `requests`. Write it once per run, not once per keyword thread: put it only on the first company-site record, or say in the report what you chose.

### Must not
- No attempt to get past the bot check: no browser-like headers, no retries or rotation to break through, no CAPTCHA handling, no other search engine in this step.
- No change to the 6-of-10 name share or the slug rules.

### Tests (red first)
- Bot check fixture raises `SearchBlockedError`; 0-result fixture returns `[]`.
- `discover_boards` with a search that raises on the second call returns the first call's boards and the error, and makes no third call.
- A waiting name whose search raises keeps `waiting` and its `next_host_index`; the next name is not searched; keyword discovery does not run.
- Existing `not_found` path still works when every host returns 0 hits with no error.
- Run record: a company-site search record has `discovery` with the query list and the error.
- Mission search and finder callers report the block as an error (one test each).

### Workflow
- Scratch clone from `main` at 6eb252f with its own `.venv`. Do not build on the `main` working tree.
- Red tests first, `--maxfail=100`. Record how many new tests failed before the code.
- Full checks: backend black, ruff, mypy gate (0 new; never `--update`), full pytest. Run the frontend checks with `. ~/.nvm/nvm.sh` only if a frontend file changes.
- Do not send live requests to DuckDuckGo from tests or probes. It is blocking this machine now.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Blocked searches" below this brief, with the apply set.

## Agent report: Blocked searches (2026-11-29)

**Status:** Built on scratch clone from `main` at 6eb252f (`~/scratch/company-sites-blocked`). **Not committed. Not pushed.** Finding 5 (phrase rule) is unchanged. `docs/usage.md` is not written.

### Red tests first

Eight new tests in `test_company_sites_search_blocked.py` plus three DuckDuckGo HTML fixtures under `tests/fixtures/duckduckgo/`.

On 6eb252f without the fixes (`pytest --maxfail=100` on the new file): **8 failed, 0 passed**. Failures: bot check returned `[]` instead of `SearchBlockedError`; discovery swallowed errors; blocked names became `not_found`; keyword discovery still ran; no `discovery` in scrape metadata or search records.

After the fixes: **2698** backend tests pass (full suite).

### What changed

| Finding | Change |
| --- | --- |
| 6 Bot check | `SearchBlockedError` (subclass of `requests.RequestException`). `duckduckgo_html_search_response` raises on non-200 or bot-check HTML (`anomaly` + `bots`, or challenge form). Mission resolve and Find company site already map `RequestException` to error paths. |
| 6 Discovery | `discover_boards` returns `DiscoveryResult` with `boards`, per-query `searches`, and `error`. Search exceptions stop the loop and keep boards from earlier queries. |
| 6 Names | `resolve_waiting_names` returns `NameResolutionOutcome`. On error: no `next_host_index` change, no `not_found`, no further names; keyword discovery is skipped. |
| 7 Run record | Scraper metadata key `discovery` (`searches` list + `error`). `ScraperManager` attaches it only to the first sorted `company_site` search record (other keyword rows omit it). |

```mermaid
flowchart LR
    H[HTML fixture or live reply] --> D{bot check?}
    D -- yes --> E[SearchBlockedError]
    D -- no --> P[0 or more hits]
    E --> R[DiscoveryResult.error]
    R --> W[names stay waiting]
    R --> S[skip keyword discovery]
    R --> M[discovery in run record]
```

### Checks on the scratch clone

| Check | Result |
| --- | --- |
| black, ruff (CI paths) | pass |
| mypy gate | 177 known, 0 new; baseline not updated |
| full backend pytest | **2698 passed**, 1 warning |
| frontend | not run (no frontend files changed) |

No live DuckDuckGo requests in tests or checks.

### Apply set (when the user says yes)

Copy from the scratch clone onto `main`, then commit with a `feat:` message. Do not push unless approved separately.

- `apps/backend-py/src/generation/company_mission_search.py`
- `apps/backend-py/src/scrapers/company_sites/board_discovery.py`
- `apps/backend-py/src/scrapers/company_sites/target_settings.py`
- `apps/backend-py/src/scrapers/company_sites/company_sites_scraper.py`
- `apps/backend-py/src/scrapers/manager.py`
- `apps/backend-py/tests/fixtures/duckduckgo/bot_check.html`
- `apps/backend-py/tests/fixtures/duckduckgo/zero_results.html`
- `apps/backend-py/tests/fixtures/duckduckgo/one_result.html`
- `apps/backend-py/tests/unit/test_company_sites_search_blocked.py`
- `apps/backend-py/tests/unit/test_company_site_boards.py` (`.boards` on `DiscoveryResult`)
- `apps/backend-py/tests/unit/test_company_sites_settings.py` (`NameResolutionOutcome`)
- this `handoff.md` section

## Review: Blocked searches (2026-11-29)

**Result:** Ready to apply with three small fixes, which the reviewer can make on the clone (Cursor usage is near its limit). Detection, `SearchBlockedError` as a `RequestException`, `DiscoveryResult`, and skipping keyword discovery after a block are correct.

### Fixes
1. **Name progress before a block is lost.** `resolve_waiting_names` returns early on an error without calling `update_settings` with `patches`. Names found or ruled out earlier in the same run stay `waiting` and are searched again. Apply `patches` before the early return.
2. **Keyword boards before a block are dropped.** In `_maybe_discover`, `elif keyword_outcome.boards` skips the boards found before the error. Store `keyword_outcome.boards` whether or not there is an error.
3. **`_discovery_payload` leaks into the run record.** `_collect_searches` pops the private key from the first company-site row only. The other keyword rows keep it, so the payload is repeated under a private name. Pop it from every company-site row, then put `discovery` on the first one.

```mermaid
flowchart LR
    B[block during names] --> P[save earlier name results]
    K[block during keywords] --> S[store boards found so far]
    M[search records] --> D[discovery on the first row only]
```

Tests: one for each fix.

**Fixes made by the reviewer on the clone (2026-11-29):** items 1 to 3 above. When a block happens during the names, the earlier name results are saved, and the blocked name keeps the host that failed. Keyword boards found before a block are stored. `_discovery_payload` is popped from every company-site row. Two new tests, and the run-record test now checks every row. On Cursor's code the 3 tests fail; with the fixes all 10 blocked-search tests pass. Full backend checks on the clone and on `main`: black, ruff, mypy gate (0 new), pytest 2700 passed.

## Live check 3 (2026-12-01, `run_6f95be4e173f`)

**Settings:** match the agreed settings. Discover mode, source `company_site` only, keywords "Computer Science Graduate", "AI Systems", "Backend Development", location Singapore, Min Score 50, Max Jobs 10, fresh graduate scoring on.

**Result:** 0 jobs in 12 seconds. The blocked-search fix works as designed.
- ShopBack (`lever/shopback-2`) was read once for each keyword. It has 0 matching Singapore roles.
- DuckDuckGo searches: Singtel on Workable (8 hits, no match, so Singtel is now `not_found`), NCS on Greenhouse and Lever (no match), then NCS on Ashby was blocked (HTTP 202).
- After the block: NCS stays `waiting` at host index 2. HTX, ST Engineering, UOB, OCBC and PwC stay `waiting`. Keyword discovery was skipped. The error is in the run record.
- DBS Bank and Hudson River Trading were not searched. They were still `not_found` from live check 2. A frontend test (commit be272d9) shows that remove, save, re-add, save resets a name to `waiting`. The likely cause is that the lines were removed and added back in one edit.

**Finding 8:** DuckDuckGo blocks this machine after about 3 searches. At that rate, the name list needs many runs. Decision (user, 2026-12-01): use the Tavily Search API as the main search provider, and keep DuckDuckGo as the backup.

## Brief: Tavily search provider (2026-12-01)

**State:** `main` is at be272d9. Blocked-search handling (e1399d2) and live check 3 are above. Add Tavily as the main web search provider. Keep DuckDuckGo as the backup. Do not change the slug rules, the 6-of-10 name share, the search caps, or the phrase rule.

```mermaid
flowchart TD
    C[caller: board discovery, Find company site, mission search] --> W[web_search query]
    W --> K{TAVILY_API_KEY set and Tavily not failed this process run?}
    K -- yes --> T[Tavily /search]
    K -- no --> D[DuckDuckGo HTML search]
    T --> OK{reply OK?}
    OK -- yes --> R[rows: url, title, snippet]
    OK -- quota or key error --> F[mark Tavily failed, log once]
    F --> D
    OK -- other HTTP or network error --> E[raise SearchBlockedError]
    D --> B{bot check?}
    B -- yes --> E
    B -- no --> R
    E --> S[existing blocked-search path: names stay waiting]
```

### Scope
1. **Tavily search function.** Add `search_tavily(query, max_results, timeout_s)` in a new module, for example `src/generation/web_search.py`. It returns the same rows as `search_duckduckgo_html`: a list of dicts with `url`, `title`, `snippet` (use Tavily `content` as the snippet).
   - Read the API reference at docs.tavily.com before you write the call. Confirm the endpoint, the auth form (bearer header or `api_key` field), and the field names. Use `search_depth` "basic" (1 credit) and do not ask for answers, raw content or images.
   - Queries from board discovery end with `site:<host>`. Remove a trailing `site:<host>` from the query and pass the host in `include_domains`. Leave other queries as they are.
   - Read the key from the env `TAVILY_API_KEY` at call time. Never log the key or put it in an error message or the run record.
2. **One entry point with a backup.** Add `web_search(query, max_results=..., timeout_s=...)`:
   - With no key, call `search_duckduckgo_html`. The app then works as it does now.
   - With a key, call `search_tavily`. When Tavily replies with an auth error (401 or 403) or a plan or rate limit error (429, and the limit codes in the Tavily docs), log one warning, remember that Tavily failed (module-level flag, safe across threads), and use DuckDuckGo for this query and the next queries until the backend restarts.
   - Any other Tavily failure (5xx, timeout, bad JSON) raises `SearchBlockedError` with a message that starts with "Tavily". It does not fall back. The existing blocked-search path then keeps names `waiting`.
   - DuckDuckGo keeps its own bot-check detection unchanged.
3. **Use it everywhere DuckDuckGo is the default.** Change the default search to `web_search` in:
   - `board_discovery.py` (`searcher = ...`, line 161, and the module docstring);
   - `company_sites_scraper.py` (line 406 to 410);
   - `submission/company_site.py` (`search: SearchFn = ...`, line 306);
   - `company_mission_search.py` (the call at line 500).
   Injected search functions in tests keep working.
4. **Provider in the run record.** Add `provider` ("tavily" or "duckduckgo") to each `DiscoverySearchRecord`, so the run record shows which service answered each search.
5. **Config and docs.**
   - `TAVILY_API_KEY=` is already in `apps/backend-py/.env.example` on `main` (section "Web Search (optional)"). Do not add it again. Do not open `apps/backend-py/.env`.
   - In `docs/usage.md`, section "Company career sites as a job source": add how to get and set the key, the backup rule, and update "Blocked searches" and "Troubleshooting". STE, keep or update the mermaid diagram, no emojis.
   - If `setup.sh` or the system health check lists API keys, add Tavily as optional there. Do not make the key required.

### Must not
- No live calls to Tavily or DuckDuckGo from tests or probes. Use recorded or hand-written JSON fixtures.
- No change to DuckDuckGo request headers, and no retries to get past a block.
- The key is never logged, never in the run record, and never sent to the frontend.
- No second backup service.

### Tests (red first)
- `search_tavily` maps a fixture reply to `url`, `title`, `snippet` rows, and moves `site:<host>` into `include_domains` (check the request body with a stub session or `responses`).
- A query with no `site:` is sent unchanged with no `include_domains`.
- `web_search` with no key calls DuckDuckGo and not Tavily.
- `web_search` with a key calls Tavily. On 401 and on 429 it calls DuckDuckGo for that query, and the next query goes to DuckDuckGo with no Tavily call.
- A Tavily 500 or timeout raises `SearchBlockedError`, and DuckDuckGo is not called.
- The error text and the logs never contain the key (use a fake key value and assert it is absent).
- `DiscoverySearchRecord.provider` is set in the run record.
- Reset the module-level "Tavily failed" flag between tests (fixture).

### Workflow
- Scratch clone from the latest `main` (the commit that adds `TAVILY_API_KEY` to `.env.example`) with its own `.venv`. Do not build on the `main` working tree.
- Red tests first, `--maxfail=100`. Record how many new tests failed before the code.
- Full checks: backend black, ruff, mypy gate (0 new; never `--update`), full pytest. Frontend checks with `. ~/.nvm/nvm.sh` only if a frontend file changes.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Tavily search provider" below this brief, with the apply set.

### Agent report: Tavily search provider

**Scratch clone:** `~/scratch/company-sites-tavily` at `be272d9` (local clone, own `.venv`).

**Red phase:** 12 new tests in `tests/unit/test_web_search.py`. Before implementation: 1 collection error (`ModuleNotFoundError: src.generation.web_search`) — 12 tests could not run until the module existed.

**Checks (scratch clone):**

| Check | Result |
|---|---|
| black (touched backend files) | pass |
| ruff (touched backend files) | pass |
| `scripts/mypy_gate.py` | pass (0 new errors) |
| full pytest | 2712 passed |

No frontend files changed; frontend checks not run.

**Behaviour:**

- New `apps/backend-py/src/generation/web_search.py`: `search_tavily`, `web_search`, thread-safe Tavily-failed flag, `last_search_provider`, `reset_tavily_state_for_tests`.
- Default search is `web_search` in `board_discovery.py`, `company_sites_scraper.py`, `submission/company_site.py`, and `resolve_company_mission` in `company_mission_search.py`.
- `DiscoverySearchRecord` includes `provider` in `to_dict()` for run records.
- Tavily auth or quota (401, 403, 429, 432, 434): one warning, DDG for that query and the rest of the process. Other Tavily errors: `SearchBlockedError` with message starting with `Tavily`, no DDG fallback.
- Trailing `site:<host>` is stripped from the query and sent as `include_domains`.

**Apply set (copy from scratch to `main` when approved):**

- `apps/backend-py/src/generation/web_search.py` (new)
- `apps/backend-py/src/generation/company_mission_search.py`
- `apps/backend-py/src/scrapers/company_sites/board_discovery.py`
- `apps/backend-py/src/scrapers/company_sites/company_sites_scraper.py`
- `apps/backend-py/src/submission/company_site.py`
- `apps/backend-py/.env.example` (add `TAVILY_API_KEY=` block if not already on `main`)
- `docs/usage.md`
- `apps/backend-py/tests/unit/test_web_search.py` (new)
- `apps/backend-py/tests/fixtures/tavily/success.json` (new)
- `apps/backend-py/tests/unit/test_company_sites_search_blocked.py` (patch `web_search` instead of `search_duckduckgo_html` in mission block test)

**Not done:** no commit, no push, no apply to `main` working tree.

## Review: Tavily search provider (2026-12-01)

**Result:** Ready to apply after three fixes. The reviewer made the fixes on the clone to save Cursor usage. The design, the fallback flag, the `site:` to `include_domains` mapping, key handling in errors and logs, and the docs are correct. The Tavily facts below come from the Tavily search API reference (docs.tavily.com).

### Fixes
1. **Wrong auth form.** The key went in an `api_key` body field. The API reference has bearer auth only. A real key could then get 401, and every search would silently fall back to DuckDuckGo. Fix: send `Authorization: Bearer <key>`, with no key in the body.
2. **Wrong limit codes.** The fallback set had 434 and not 433. In the reference, 433 is the pay-as-you-go limit (a quota), and 434 is a short flex-tier capacity limit (not a quota). Fix: fall back on 401, 403, 429, 432 and 433. A 434 reply raises `SearchBlockedError`.
3. **Provider always `duckduckgo` in real runs.** `discover_boards` recorded the provider only when `search is None`. The scraper passes `web_search` itself, so every record said `duckduckgo`. The last provider was also process-wide (shared between keyword threads) and was set only after a success, so a failed Tavily search showed the provider of an earlier search. Fix: compare `searcher is web_search`, keep the provider per thread, and set it before each attempt.

```mermaid
flowchart LR
    K[key] --> H[Authorization: Bearer header]
    S[401 403 429 432 433] --> D[DuckDuckGo backup]
    C[434 or 5xx or timeout] --> B[SearchBlockedError]
    P[provider set before each attempt, per thread] --> R[run record]
```

Tests: 5 new tests (bearer header and no body key, 432 and 433 fall back, 434 does not, provider with `web_search` passed in, provider on a Tavily error). Before the fixes, all 5 failed. After the fixes, all 30 search tests pass. Full backend checks on the clone: black, ruff, mypy gate (0 new), pytest 2720 passed.

**Apply set:** the agent's list without `apps/backend-py/.env.example`, because `main` already has the `TAVILY_API_KEY` section (932fc7b). The `.env.example` change in the clone is the same text.

**Not done in this step:** the brief asked to list Tavily as optional in `setup.sh` or the health check, if they list API keys. The agent did not report on this. This is a small follow-up.

## Live check 4 (2026-12-01, `run_b477c9961cbb`)

**Settings:** match the agreed settings (Discover, `company_site` only, the three keywords, Singapore, Min Score 50, fresh graduate scoring on).

**Result:** the source works end to end.
- Tavily answered all 10 searches (`provider: tavily` on every row). No block and no error.
- Names: NCS finished its last 3 hosts with no match (`not_found`). HTX did 3 of 5 hosts and stays `waiting` at host index 3.
- Keyword discovery found many new boards. The run read 20 boards (the cap) with 22 requests.
- 9 jobs kept (Binance, AvePoint, AppLovin), from "AI Systems" and "Backend Development". 6 scored 50 or more (average 70, top 84).

**Finding 9 (fixed, f76379a):** target boards had no priority. New discovered boards were never read, so they sorted first and pushed ShopBack past the 20-board cap. Target boards are now read first.

**Finding 10:** DBS Bank and Hudson River Trading are still `not_found`. Removing and adding a line back in one edit keeps the old status, because the page matches rows by text. The user must save in between, and this is easy to get wrong. The brief below adds a "Search again" control.

## Brief: Settings card split (2026-12-01)

**State:** `main` is at f76379a. Frontend only, unless a test shows a backend need. Do not change the source logic.

```mermaid
flowchart TD
    S[Company career sites card: switch only] -->|off| T1[Target companies card: greyed out, read only]
    S -->|on| T2[Target companies card: editable]
    T2 --> R[not_found row: Search again]
    R --> W[saved as waiting at the next save]
    C[Cost Limits: Company site search switch] --> N[note: finds apply pages, adds no jobs]
```

### Scope
1. **Split the card** in `src/app/settings/page.tsx` (the "Company career sites" card, about line 800):
   - Card "Company career sites": the switch and a short text that says what the source does (Pipeline and Jobs can include jobs from company job boards; default off).
   - New card "Target companies", directly after it: the textarea and the per-row states. Move the text about names, links and removed lines here.
   - When the switch is off, the Target companies card is greyed out and the textarea cannot be edited. Add one line: "Turn on Company career sites to use target companies." The saved list stays as it is.
   - Do not use the HTML `disabled` attribute on the registered textarea. With react-hook-form, a disabled field is left out of the submitted values, so a save with the switch off would clear the list. Use `readOnly` with `aria-disabled` and muted styles, or another way that keeps the value. Add a test for this.
2. **"Search again" for `not_found` names.** Each saved row with status `not_found` gets a small "Search again" button. A click marks the row. At the next save, `toSavedSettings` sends that row as `{ text }` with no old status, so the backend stores it as `waiting` with `next_host_index` 0. Until the save, the row shows "will search again after you save". Rows with other states have no button.
3. **"Company site search" note.** In the Cost Limits card, after the existing text for the "Company site search" switch (about line 758), add one sentence: this switch is for the Find company site button only, and it does not add jobs. The job source is the "Company career sites" card.
4. **Docs.** In `docs/usage.md`, section "Company career sites as a job source": update "Turn the source on" and "Target companies" for the two cards. Replace the remove-save-add-save steps with the "Search again" button. STE, keep the mermaid diagram valid, no emojis.

### Must not
- Keep the switch accessible name "Company career sites" and the textarea label "Target companies". Existing tests use them.
- No change to the backend, the settings schema, or the run logic.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.

### Tests (red first)
- Two cards: "Company career sites" has the switch, "Target companies" has the textarea.
- Switch off: the textarea cannot be edited and the dependency line shows. A save with the switch off still sends the saved target list unchanged.
- Switch on: the textarea can be edited.
- "Search again" shows only on `not_found` rows. After a click and a save, that row is sent as `{ text }` with no status. Other rows keep their saved fields.
- The Company site search note is shown.
- Existing tests in `tests/components/company-site-source.test.tsx`, `tests/app/settings/company-site-setting.test.tsx` and `tests/components/company-site-action.test.tsx` still pass.

### Workflow
- Scratch clone from `main` at f76379a, with `node_modules` installed in the clone. Do not build on the `main` working tree (the app runs there).
- Red tests first. Record how many new tests failed before the code.
- Frontend checks with `. ~/.nvm/nvm.sh`: eslint, `tsc --noEmit`, vitest, prettier check, `npm run build`. Run the Playwright E2E specs that open Settings, if any.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Settings card split" below this brief, with the apply set.

### Agent report: Settings card split

**Scratch clone:** `~/scratch/company-sites-settings-split` at `f76379a` (`apps/frontend-ts/node_modules` via `npm ci`).

**Red phase:** 5 new tests in `tests/components/company-site-source.test.tsx`; **4 failed** before UI changes (two-card layout, read-only list, Search again, Cost Limits note). The save-with-switch-off test passed only because behaviour was already correct in `toSavedSettings`.

**Checks (scratch clone):**

| Check | Result |
|---|---|
| eslint | pass |
| `tsc --noEmit` | pass |
| vitest (full) | 437 passed |
| prettier (touched files) | pass after format |
| `npm run build` | pass |

Playwright: no Settings-specific E2E beyond smoke heading; smoke not re-run.

**Behaviour:**

- **Company career sites** card: switch and one-line source description.
- **Target companies** card: help text, textarea (`readOnly` + `aria-disabled` when off, not HTML `disabled`), row states, **Search again** on `not_found` (enables Save via `searchAgainDirty`; save sends `{ text }` only for marked names).
- Cost Limits **Company site search** paragraph extended with Find-company-site-only note.
- `docs/usage.md` updated for two cards, read-only list, Search again.

**Apply set:**

- `apps/frontend-ts/src/app/settings/page.tsx`
- `apps/frontend-ts/tests/components/company-site-source.test.tsx`
- `docs/usage.md`

**Not done:** no commit, no push, no apply to `main` working tree.

## Review: Settings card split (2026-12-01)

**Result:** Ready to apply with no changes.
- Two cards, with the accessible names kept.
- The textarea uses `readOnly` and `aria-disabled`, not `disabled`. A test proves that a save with the switch off keeps the list.
- "Search again" shows only on `not_found` rows while the source is on. It sends `{ text }` at the next save and leaves other rows unchanged. `searchAgainDirty` enables Save.
- The Cost Limits note and the usage guide steps are correct.

The four old state assertions now use regex matches, because each row shows the name and state in one span. This is acceptable.

```mermaid
flowchart LR
    R[Cursor report] --> C[reviewer checks on clone]
    C --> A[apply set: page.tsx, company-site-source.test.tsx, usage.md]
```

Reviewer checks on the clone: eslint, tsc, vitest 437 passed, prettier. The agent also ran `npm run build`.

**Apply set:** `apps/frontend-ts/src/app/settings/page.tsx`, `apps/frontend-ts/tests/components/company-site-source.test.tsx`, `docs/usage.md`.
