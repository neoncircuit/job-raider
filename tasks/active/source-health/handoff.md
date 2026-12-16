# Handoff: Company Names, then Source Health

Read `task.md` first, then `notes.md`. This handoff has two parts. Do Part A, then Part B, in one sitting. Do not make a clone or a worktree. Commit only the files that each part names. Never use `git add -A`. Do not push, and do not change `main`.

If one step is blocked (for example a step that needs `sudo`), write the block and the exact command in `notes.md`, then go on with the next step.

```mermaid
flowchart TD
    A[Part A: company-names on task/company-names] --> A9[Part A report in tasks/active/company-names/notes.md]
    A9 --> H0[H0 checks, no code]
    H0 --> H1[H1 red tests]
    H1 --> H2[H2 source_health in run status]
    H2 --> H3[H3 JSearch stop and MCF retry]
    H3 --> H4[H4 default sources: JobStreet off, Careers@Gov on]
    H4 --> H5[H5 make sources-check]
    H5 --> H6[H6 setup.sh]
    H6 --> H7[H7 digest line]
    H7 --> H8[H8 Pipeline page table]
    H8 --> H9[H9 docs, checks, report]
```

## Part A: company-names
- Follow `tasks/active/company-names/handoff.md` (steps N0 to N5) on the branch `task/company-names`, made from `main`.
- Commit the files that handoff names. Fill in `tasks/active/company-names/notes.md`.
- Then go on to Part B. Do not wait for a review.

## Part B: source-health
Make the branch `task/source-health` from the tip of `task/company-names`.

1. H0, checks (write the results in `notes.md`; no key, token or `data/` content in any file):
   - MyCareersFuture: send one search by hand with the same request as the scraper ("Software Engineer", page size 20). Then send it with page size 10. Record the status and the time. Then send 3 searches at the same time. Is the 504 caused by parallel calls, by the page size, or by the server at all times?
   - JobStreet: send one search by hand. Record the status. Do not change headers to look like a browser.
   - JSearch: read the scraper. How many calls does one run make, and how close together? Write down if the 429 can come from calls that are too close together. The user checks the plan.
   - Careers@Gov: run the scraper once with its switch on in the test process only (not in `.env`). Does the data feed download? How many Singapore jobs does it give for "Software Engineer"? How long does it take? This decides D2.
   - LinkedIn: write in `notes.md` the command for the user: `cd apps/backend-py && sudo .venv/bin/python -m playwright install-deps chromium`. If the packages are already there (`ldconfig -p | grep libasound`), start the Chromium shell once and record if it starts.
2. H1, tests first. Record the red count.
   - Scraper manager tests (or a new `test_source_health.py`): `source_health` from the `searches` metadata; the JSearch stop after 403 or 429; MyCareersFuture runs one search at a time while other sources stay parallel; the default source set (D1, D2).
   - MyCareersFuture scraper tests: retry on 504 and on a time-out, at most 2 retries, with a back-off; no retry on 4xx.
   - The status route test: `GET /api/pipeline/status/<run_id>` returns `source_health`.
   - `GET /api/jobs/sources` test: JobStreet listed, marked not in the default set.
   - A test for the source check script with fake scrapers.
   - `apps/backend-py/tests/unit/test_digest_format.py`: the "Sources with errors" line.
   - A frontend unit test for the Pipeline page "Sources" table.
3. H2, run status:
   - Build `source_health` from the scrape stage `searches` metadata: one entry for each source with `source`, `searches`, `failed`, `skipped`, `listings`, `first_error`.
   - `first_error` is 120 characters or fewer. Remove HTML bodies, URL query strings and anything that looks like a key.
   - Add it to the status response model and the status route. Old runs without the metadata return an empty list.
4. H3, source behaviour:
   - JSearch: on HTTP 403 or 429, stop the remaining JSearch searches of the run. Record them as skipped with the reason "stopped after HTTP 403" (or 429). Log one line, not one for each search.
   - MyCareersFuture: run its searches one at a time (the other sources keep `max_workers`). Retry a 504 or a time-out at most 2 times, with a back-off of a few seconds. Use the page size that H0 shows to work. Keep the hard result caps and the rate limit.
5. H4, default sources:
   - Add a default set: the sources that a run uses when the request gives no sources. JobStreet is not in it (D1). `available_sources()` still lists JobStreet, so a user can select it.
   - Careers@Gov (D2): if H0 shows that the feed works, change the default of `careersatgov_enabled()` to on, so `CAREERSATGOV_ENABLED=false` still turns it off. Update the comment in `apps/backend-py/.env.example`.
   - `GET /api/jobs/sources` returns, for each source, if it is in the default set. The Pipeline and Jobs pages select only the default set at first.
6. H5, `make sources-check`:
   - A new script `apps/backend-py/scripts/sources_check.py` and a Makefile target `sources-check` (add it to `help` and `.PHONY`).
   - For each available source (also JobStreet), one search "Software Engineer", Singapore, at most 5 results, with a time limit. Print one line for each source: label, OK or the short error (same cleaning as `first_error`), listings, seconds. Print a note that the JSearch line uses 1 call of the plan. Exit 0.
7. H6, `setup.sh`:
   - Install the Playwright system packages through the backend `.venv` with `sudo .venv/bin/python -m playwright install-deps chromium`, then `.venv/bin/python -m playwright install chromium`. Today the step runs only when a `playwright` command is on `PATH`, so it can skip without a message. Skip with a clear message when `sudo` is not available. Run `bash -n setup.sh`.
8. H7, digest (`automation/n8n/morning-digest.json`):
   - Format digest reads `source_health` from Read run status. When a source has a failed or skipped search, add one line after the header: "Sources with errors: LinkedIn (7 of 7), JSearch (7 of 7)". Use the source labels that the digest already has. Escape the text for HTML.
   - When all sources pass, add nothing. When no job is new, the digest still sends the line.
   - Write in `notes.md` the exact change the user must paste in the n8n Format digest node, as for earlier digest changes.
9. H8, Pipeline page (`apps/frontend-ts/src/app/pipeline/page.tsx`, `apps/frontend-ts/src/lib/api/pipeline.ts`):
   - Add `source_health` to the status type. Show a "Sources" table for the current or last run: source label, searches, failed, skipped, listings, first error. Mark a source with failed searches clearly, with text, not only colour.
   - Frontend unit test, lint, type check, format check.
10. H9, docs, checks and report:
    - `docs/usage.md`: a short section "When a source fails", with the digest line, the Pipeline page table, `make sources-check`, the LinkedIn system packages, the JSearch plan check, and the default sources (JobStreet off, Careers@Gov on). STE, with a mermaid diagram.
    - `docs/lessons.md`: one entry. A source that fails on every run for days was not seen, because only the log showed it.
    - One `CHANGELOG.md` line under Unreleased for each user-visible change.
    - black, ruff, mypy gate (0 new errors), full pytest, frontend unit tests, path guard after `git add`.
    - Give the reviewer the steps for R10. Fill in `notes.md`; tick the criteria that passed.

## Files to commit (Part B)
- `apps/backend-py/src/scrapers/manager.py`, `mycareersfuture_scraper.py`, `jsearch_scraper.py`, `careersatgov_scraper.py`
- `apps/backend-py/src/api/routes/pipeline.py`, `apps/backend-py/src/api/routes/jobs.py`, `apps/backend-py/src/api/models/responses.py`
- Other backend files that the default source set needs (name them in the report)
- `apps/backend-py/scripts/sources_check.py`, `apps/backend-py/.env.example`, `Makefile`, `setup.sh`
- `automation/n8n/morning-digest.json`
- `apps/frontend-ts/src/app/pipeline/page.tsx`, `apps/frontend-ts/src/lib/api/pipeline.ts`, the Jobs page source list file if D1 changes it
- The test files from H1
- `docs/usage.md`, `docs/lessons.md`, `CHANGELOG.md`
- `tasks/active/source-health/task.md`, `notes.md`

## Report
For each part give: the red count, the check results, the commit hashes, and the blocks. For Part B also give: the H0 results, the D2 result, the commands the user must run (`sudo` packages, and the two `.env` lines to check: `CAREERSATGOV_ENABLED` and `JOBSTREET_ENABLED`), the n8n paste step, and the steps for R10. Do not push.
