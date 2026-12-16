# Task: Source Health for the Morning Discover Run

## Goal
Make the failing job sources work again where possible, add Careers@Gov to the runs, and make a failing source visible in the digest, on the Pipeline page, and with a quick check command. Today the backend log is the only place that shows a failed source.

## Background
The backend log for the runs of 2026-12-14, 2026-12-15 and 2026-12-16 shows the result of each source for each of the 7 keyword searches. `notes.md` has the full table. In short:

| Source | Result on each of the 3 days | Cause in the log |
|---|---|---|
| LinkedIn | 7 of 7 failed | The Playwright Chromium shell does not start: `libasound.so.2` is missing in WSL. |
| JSearch | 7 of 7 failed | HTTP 429 "Too many requests" (5 to 6 calls) and HTTP 403 "You are not subscribed to this API" (1 to 2 calls). |
| JobStreet | 7 of 7 failed | HTTP 403 with an HTML block page. |
| MyCareersFuture | 6 of 7 failed | HTTP 504 "Endpoint request timed out", or a client time-out. One search works each day. |
| Company sites | works | 0 to 20 jobs for each search. |
| Careers@Gov | not in the run | `CAREERSATGOV_ENABLED` is off by default. |

The run status (`GET /api/pipeline/status/<run_id>`), the Pipeline page and the digest show no source errors. The scrape stage already records a count or an error for each source and search in its `searches` metadata, but the status API does not return it.

```mermaid
flowchart LR
    W[morning.sh] --> N[n8n digest workflow]
    N --> S[POST /api/pipeline/start]
    S --> M[ScraperManager]
    M --> L[LinkedIn: browser will not start]
    M --> J[JSearch: 403 and 429]
    M --> B[JobStreet: 403 block page]
    M --> C[MyCareersFuture: 504]
    M --> K[Company sites: OK]
    M -. new .-> G[Careers@Gov]
    M --> R[searches metadata]
    R -. new .-> T[Run status: source_health]
    T -. new .-> D[Digest line]
    T -. new .-> P[Pipeline page table]
    X[make sources-check] -. new .-> M
```

## Order of Work
1. Part A: the `company-names` task (`tasks/active/company-names/`), on its own branch `task/company-names`, as its handoff says.
2. Part B: this task, on the branch `task/source-health`, made from the tip of `task/company-names`. Both briefs change `automation/n8n/morning-digest.json`; this order keeps one change on top of the other.
3. Do not apply either branch to `main` and do not push. The reviewer applies them in this order.

## Decisions (made by the user on 2026-12-16)
- D1. JobStreet: off by default. A run that gives no sources leaves JobStreet out. Keep the scraper. The Pipeline and Jobs pages still list JobStreet as a choice, not selected.
- D2. Careers@Gov: on by default, if H0 shows that its data feed works. If H0 shows that it does not work, leave it off, record why in `notes.md`, and go on.

## Constraints and Context
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. Do not print API keys, key names from `.env`, or the process environment.
- The user checks the JSearch plan on RapidAPI. The code must not try to find out the plan with the key.
- The user runs commands that need `sudo`. The agent writes the exact command in `notes.md` and goes on with the other steps.
- The user's `.env` can set `CAREERSATGOV_ENABLED` or `JOBSTREET_ENABLED`. The agent cannot read it. Tell the user in the report to check these two lines.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.
- Do not add a way around bot protection (no stealth plug-ins, no rotating proxies, no CAPTCHA solving, no faked browser fingerprints). A source that blocks plain requests stays blocked.
- Mid Level jobs must stay in fresh graduate results. Do not change scoring.
- Tracked files must contain no full host paths (a guard test enforces it). Never run `apps/backend-py/scripts/mypy_gate.py --update`.
- Documentation in ASD-STE100 Simplified Technical English with a mermaid diagram and no emojis.
- No clone or worktree. Commit only the files that `handoff.md` names. Never `git add -A`.
- If a step is blocked (for example a `sudo` step), write the block in `notes.md` and go on with the next step. Do not stop the whole task for one blocked step.

## Acceptance Criteria
Pass rules are fixed before measurement. If a rule fails, report the numbers and stop that part; do not tune after the run.

- [ ] R1. Unit tests: the status API returns a `source_health` list with, for each source, the number of searches, failed, skipped, listings, and the first error in 120 characters or fewer (no key, no URL query string, no HTML).
- [ ] R2. Unit tests: after a JSearch answer of HTTP 403 or 429, the run makes no more JSearch calls. The other JSearch searches are recorded as skipped with the reason.
- [ ] R3. Unit tests: MyCareersFuture retries a 504 or a time-out at most 2 times with a back-off, does not retry a 4xx, and runs its searches one at a time. The other sources keep their parallel searches.
- [ ] R4. Unit tests (Node harness): the digest shows one line "Sources with errors: <label> (<failed> of <searches>), ..." when a source has a failed or skipped search, and no line when all searches pass.
- [ ] R5. `setup.sh` installs the Playwright system packages for Chromium through the backend `.venv` (`python -m playwright install-deps chromium`, with `sudo`) and installs the browser through the same `.venv`. The step skips with a clear message when `sudo` is not available. `bash -n setup.sh` passes.
- [ ] R6. Unit tests: a run with no sources given does not search JobStreet (D1). `GET /api/jobs/sources` still lists JobStreet and marks it as not in the default set. The Pipeline and Jobs pages show it not selected.
- [ ] R7. Unit tests: Careers@Gov is in the default sources when its switch is not set (D2), and stays off when the switch is set to a falsey value.
- [ ] R8. `make sources-check` runs one small search ("Software Engineer", at most 5 results) on each available source and prints one line for each: source, OK or the short error, the number of listings, and the time. It prints no key. It notes that the JSearch line uses 1 call of the plan. Unit tests with fake scrapers.
- [ ] R9. The Pipeline page shows a "Sources" table for the current or last run: source label, searches, failed, skipped, listings, first error. Frontend unit test; frontend lint, type check and format check pass.
- [ ] R10. Live run by the reviewer, after the user installs the system packages: one discover run in dry run mode. Pass when (a) LinkedIn shows no `libasound` or launch error (0 listings is allowed; record the count), (b) MyCareersFuture has 5 or more of 7 searches without an error, (c) JSearch makes at most 1 call when the first call gets 403 or 429, (d) JobStreet is not searched, (e) Careers@Gov has no error (0 listings is allowed; record the count), (f) the digest shows the "Sources with errors" line for each source with an error.
- [ ] R11. black, ruff, mypy gate (0 new errors), full pytest, frontend unit tests, path guard after `git add`.

## Status
`ready` (Part A `company-names` first, then Part B; for Cursor)
