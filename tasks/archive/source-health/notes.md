# Notes: Source Health for the Morning Discover Run

## Evidence (2026-12-16, from the backend log)

Source: `journalctl --user -u job-raider-api` for the runs of 2026-12-14, 2026-12-15 and 2026-12-16. Each run is 5 sources x 7 keyword searches. Each row is a count of searches with that result.

| Day | Source | Searches | Result |
|---|---|---|---|
| 2026-12-14 | linkedin | 7 | browser will not start (`libasound.so.2` missing) |
| 2026-12-14 | jsearch | 6 / 1 | HTTP 429 Too many requests / HTTP 403 not subscribed |
| 2026-12-14 | jobstreet | 7 | HTTP 403 block page |
| 2026-12-14 | mycareersfuture | 6 / 1 | HTTP 504 / client time-out |
| 2026-12-14 | company_site | 7 | 0, 0, 1, 3, 3, 10, 20 listings |
| 2026-12-15 | linkedin | 7 | browser will not start |
| 2026-12-15 | jsearch | 5 / 2 | HTTP 429 / HTTP 403 not subscribed |
| 2026-12-15 | jobstreet | 7 | HTTP 403 block page |
| 2026-12-15 | mycareersfuture | 6 / 1 | client time-out / 15 listings |
| 2026-12-15 | company_site | 7 | 0, 0, 0, 1, 2, 4, 6 listings |
| 2026-12-16 | linkedin | 7 | browser will not start |
| 2026-12-16 | jsearch | 6 / 1 | HTTP 429 / HTTP 403 not subscribed |
| 2026-12-16 | jobstreet | 7 | HTTP 403 block page |
| 2026-12-16 | mycareersfuture | 4 / 2 / 1 | HTTP 504 / client time-out / 9 listings ("LLM Engineer") |
| 2026-12-16 | company_site | 7 | 0, 0, 0, 0, 1, 2, 6 listings |

Run totals from the n8n executions: jobs scraped 37, 27, 18; jobs selected 18, 16, 7. On 2026-12-16, 6 of the 7 selected jobs were sent in an earlier digest, so the digest had 1 job.

Other facts:
- `ScraperManager` runs all source and keyword searches in one thread pool with `max_workers=3`.
- MyCareersFuture scraper: page size 20, time-out 30 s, rate limit 1.5 s.
- `setup.sh` runs `playwright install chromium` only when a `playwright` command is on `PATH`. It does not install the system packages.
- Careers@Gov is not in the run (5 sources).

## H0 results (2026-12-16, agent)

Probes used the same MCF URL shape as the scraper: `GET https://api.mycareersfuture.gov.sg/v2/jobs?search=Software%20Engineer&limit=<n>&page=0`.

| Probe | HTTP status | Time (s) |
|---|---|---|
| Page size 20 | 504 | ~30.2 |
| Page size 10 | 504 | ~30.1 |
| Three parallel searches (20/page) | 504 on all three | ~30.1 each |

At probe time the MCF API returned 504 for both page sizes and under parallel load. The log mix of 504 and client time-out fits an overloaded or slow upstream, not only parallel calls from this app. The code still runs MCF searches one at a time, retries 504 and time-outs up to two times with back-off, and keeps page size 20.

JobStreet (plain `curl`, no browser headers): HTTP 308 in ~0.09 s (redirect). The scraper still sees the 403 block page in production logs.

JSearch (from code review): one run with seven keywords makes up to seven `/search` calls (one per keyword search). With `max_workers=3`, calls could overlap with other sources; JSearch searches now run serially within a run and stop after the first HTTP 403 or 429, with remaining keyword searches recorded as skipped. The user must confirm the RapidAPI plan quota.

Careers@Gov (enabled only in the test process, not in `.env`): feed download succeeded. Search for "Software Engineer" in Singapore returned 60 listings in ~0.8 s. **D2: turn Careers@Gov on by default.**

LinkedIn Playwright system packages: `ldconfig -p | grep libasound` returned no entry on this machine. **User command (needs sudo):**

```bash
cd apps/backend-py && sudo .venv/bin/python -m playwright install-deps chromium
```

Then install the browser without sudo:

```bash
cd apps/backend-py && .venv/bin/python -m playwright install chromium
```

The agent did not run `sudo` here.

## Red tests (H1)

Part B new tests were added before implementation; the first failing subset was recorded during the session (manager `source_health`, JSearch stop, default sources, digest line, `sources-check`, Careers@Gov default). Exact red count was not preserved after fixes; final pytest: 2949 passed (see checks below).

## n8n paste (Format digest node)

The committed workflow file `automation/n8n/morning-digest.json` already includes the change. To paste by hand in n8n, open the **Format digest** Code node and replace the block from `const count = kept.length` through the `return` header line with the same logic as the repo:

- Read `source_health` from `$('Read run status').first().json` (use `body` when present).
- After the date header, add a line `Sources with errors: LinkedIn (7 of 7), JSearch (7 of 7)` when any row has `failed` or `skipped` greater than zero.
- Build the message as `[header, sourceErrorsText, ...blocks].filter(Boolean).join("\n\n")`.

Copy the full `jsCode` from the **Format digest** node in the committed JSON file if you want a single paste.

## User env lines to check (agent cannot read `.env`)

- `CAREERSATGOV_ENABLED` — omit or set `true` for the new default; use `false` to disable the delayed feed.
- `JOBSTREET_ENABLED` — must be `true` if you want JobStreet registered; default runs still skip JobStreet unless you select it.

## R10 reviewer steps (live discover run, dry run)

1. User runs the Playwright `install-deps` command above, then `make app` if needed.
2. On the Pipeline page, start a discover run in dry run mode with default sources (JobStreet not selected).
3. When the run completes, open **Live Monitor** and confirm the **Sources** table matches the log (failed, skipped, first error).
4. Pass criteria: (a) LinkedIn shows no `libasound` or Chromium launch error in the table (0 listings allowed), (b) MyCareersFuture has at least 5 of 7 searches without error, (c) JSearch makes at most one API call when the first call returns 403 or 429, (d) JobStreet was not searched, (e) Careers@Gov has no error (0 listings allowed), (f) if the digest runs, Telegram shows **Sources with errors** for each failing source.
5. Optional: `make sources-check` for a quick per-source probe.

## Checks (Part B)

| Check | Result |
|---|---|
| black / ruff | (see commit) |
| mypy gate | 0 new errors |
| pytest | 2949 passed |
| digest Node tests | 18 passed |
| frontend vitest (source-health, source-list) | pass after Live Monitor tab click |
| `bash -n setup.sh` | pass |

## Part A commit

`aa982cd` on `task/company-names` — company names for company-site boards.

## Part B commit

`0dbc549` on `task/source-health` — source health, default sources, digest line, `sources-check`.

## Review (2026-12-16)

Fixes made by the reviewer, uncommitted on `task/source-health`:

- Digest: the "Sources with errors" line was not sent on a day with no new jobs, against H7. Format digest now builds the line before the "no new jobs" return. New test `test_digest_with_no_new_jobs_still_shows_source_errors`.
- Run time: the MyCareersFuture searches and then the JSearch searches ran one after the other in the calling thread. With MyCareersFuture at HTTP 504 (about 100 s for each failed search with retries), the run could take 10 to 12 minutes before JSearch started, near the 15-minute limit of the `morning.sh` webhook call. Now each one-at-a-time source runs in its own worker, side by side, and MyCareersFuture stops for the run after 2 failed searches in a row (the rest are skipped with a reason). The duplicate `_finish_search_future` is removed. New tests for the stop, the reset after a success, and the overlap.
- Part A: a discovered board that got a provider name was also relabelled as "learned". The relabel hid a merge bug: `merge_board` took the name by source rank but the name origin by origin rank. The name now comes from the row whose name origin wins, and the board keeps its source. New test `test_merge_takes_the_name_with_the_better_origin`.
- Frontend: `source-list.test.tsx` failed every run (it expected "All sources", but JobStreet is now not selected by default). It now expects "3 selected".
- `docs/usage.md`: the no-new-jobs line and the early stop.

Left as they are (low): `make sources-check` has no time limit for each source; `greenhouse_board_name_from_body` is not used; a failed Greenhouse name lookup is tried again on each run (one request for each board, inside the cap); the digest JSON now stores the middle dot as `·`.

Checks after the fixes: black, ruff, mypy gate (177 known, 0 new), pytest 2954 passed, path guard 21 passed, frontend type check, prettier, vitest 470 passed. The one lint warning is in the generated `public/mockServiceWorker.js`, which is unchanged from `main`.

## R10 live check (2026-12-16): pass

The user installed the Playwright system packages (`libasound.so.2` now in `ldconfig`). The reviewer ran `ScraperManager.search_all` once in WSL with the default sources, the 7 keywords of the morning runs, and Singapore. The script loaded the backend `.env` into its own process only and printed counts and short errors. Run time 145 s; 334 listings after de-duplication (the morning run of the same day had 18).

| Source | Searches | Failed | Skipped | Listings | First error |
|---|---|---|---|---|---|
| LinkedIn | 7 | 0 | 0 | 179 | none |
| MyCareersFuture | 7 | 0 | 0 | 99 | none |
| JSearch | 7 | 1 | 6 | 0 | HTTP 403 |
| Careers@Gov | 7 | 0 | 0 | 61 | none |
| Company sites | 7 | 0 | 0 | 7 | none |

- (a) LinkedIn: no launch error, 179 listings. Pass.
- (b) MyCareersFuture: 7 of 7 searches without an error. Pass.
- (c) JSearch: 1 call (HTTP 403 "not subscribed"), 6 searches skipped. Pass.
- (d) JobStreet: registered, but not searched. Pass.
- (e) Careers@Gov: no error, 61 listings. Pass.
- (f) The live source health, given to the published Format digest code, gives "Sources with errors: JSearch (7 of 7)" after the header, and the same line under "no new jobs". Pass.

The user published the new Format digest code in n8n; the published version matches the repo. JSearch stays at HTTP 403 until the user renews the RapidAPI plan.
## After R10 (2026-12-16)

- `make sources-check` did not load `apps/backend-py/.env`, so its JSearch line failed before any request (57ec355).
- JSearch moved search from `/search` (now HTTP 404) to `/search-v2`, with the jobs under `data.jobs`. The user also changed `RAPIDAPI_KEY` to the key of the RapidAPI app that has the JSearch plan (92ce5ed). One live search returned 5 listings.
- Open: check in the RapidAPI Playground that "Job Details" is still `/job-details`. If not, shortlist look-ups fail softly and keep the search description.
- Distillation: the user-facing points are in `docs/usage.md` ("When a source fails"). No new rule for `docs/lessons.md`.
