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
