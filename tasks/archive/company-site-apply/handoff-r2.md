# Hand-over: Company Site Finder, Rule R2 Fixes

For the coding agent. Read `CLAUDE.md`, `AGENTS.md`, `tasks/todo.md`, the recent sections of `docs/lessons.md`, then `task.md`, `notes.md` (section "S4 live check, rule R2 (2026-12-08)") and `handoff.md` in this folder. This file replaces the workflow part of `handoff.md`: do not use a scratch clone.

## State (2026-12-08)

S1 to S4 are on `main`. The live check (rule R2) failed:

| Measure (15 MyCareersFuture jobs) | Result | Rule R2 |
|---|---:|---|
| Wrong-company links | 0 | 0: passed |
| Exact or careers-page links | 0 | at least 8: failed |

The live check also found a defect that can show a wrong-company link. This hand-over has two parts. Do part 1 first.

```mermaid
flowchart TD
    A[Part 1: result belongs to one job] --> B[Part 2a: skipped-host evidence]
    B --> C[Part 2b: new fixture cases, labels first]
    C --> D[Part 2c: wider candidate rule]
    D --> E{R1 on all cases}
    E -- passed --> F[Checks, then user: Yes, apply it]
    E -- failed --> G[Report the numbers and stop]
    F --> H[Live check again: rule R2]
```

## Part 1: the result belongs to one job (defect)

- Cause: `CompanySiteAction` (`apps/frontend-ts/src/components/jobs/company-site-action.tsx`) keeps `result` and `searching` in `useState`. `job-detail.tsx` renders `<CompanySiteAction job={job} />` with no `key`, and the job detail stays mounted when the user selects another job. The old result stays on the screen and no request is sent for the new job.
- Effect: after "Find company site" on job A, job B shows job A's result. When job A has a link, job B shows "Apply on company site" with job A's URL. "Applied on company site" on job B would then record job A's URL.
- Seen live (2026-12-08): job 2 showed job 1's "No company page was verified" message; the browser network log had no request for job 2.
- Red test first (vitest): render the job detail (or `CompanySiteAction`) with job A, find a link for A (mocked fetch), then render again with job B. Expect: no A link and no A message on the screen, the "Find company site" button is shown, and no request for B until the user clicks. Also test that a slow response for A that arrives after the switch to B is not shown for B.
- Fix: the smallest change that passes, for example `key={job.job_id}` on `CompanySiteAction` in `job-detail.tsx`, or a reset of the state when `job.job_id` changes. Check the other job-detail components that keep per-job state in the same way (for example `ApplicationFiles`), and fix them in the same way when they have the same defect, each with a red test.

## Part 2: more links without wrong links

### 2a. Evidence says why each result was skipped

- Today a "none" result says only "no verified page among 8 search results". Add evidence that shows, for each search result, its host and the reason: portal, not an ATS or company domain, fetch failed, company not named, title does not match. Host names only; no page text.
- Red test first: a "none" result for a fixture case lists the skipped hosts with their reasons.

### 2b. New fixture cases, labels before code

Add cases to `apps/backend-py/tests/fixtures/company_site/cases.json` (constructed companies and pages only; no real posting copied). Write the labels before any finder change, run the tests, and see the positive cases fail. Do not change the labels of cs-01 to cs-23.

| Case | Situation | Expected |
|---|---|---|
| Acronym domain | "Northbridge Institute of Technology": posting on `careers.nbit.edu.sg`; page title has the job title; page text names the full company | exact |
| Acronym collision | "Northbridge Institute of Technology": careers page on `nbit.com`, a different company whose page does not name the full company | none |
| Brand hiring domain | "Lumen Analytics": careers page on `lifeatlumen.com`; page names the full company; careers word in the title | careers |
| Domain is the first words only | "Harbourline Automotive Singapore": careers page on `harbourline.com`; page names the full company | careers |
| First-word domain of another company | "Acme Logistics": careers page on `acme.com` that names "Acme Robotics" and not "Acme Logistics" | none |
| Job board or news page | a page on an unknown domain that names the company and the job title (for example a job-news article) | none |
| Recruitment agency posting | the job's company is an agency; results show only the agency's own job list and portals | none |

Add more cases when a fix needs them. Write the reason for each new case in `notes.md`.

### 2c. Wider candidate rule

- Today a result is fetched only when its host is a known ATS host, or when the first label of its registrable domain equals the whole cleaned company name (`_is_company_domain` in `apps/backend-py/src/submission/company_site.py`).
- Change the rule so that the positive cases above pass and the negative cases stay "none". Every link must still come from a fetched page that names every word of the cleaned company name. The domain must still relate to the company (for example: initials of the company words without "of", "and", "the"; or a domain label that contains the first company word of at least four letters). A page on an unknown domain is never enough by itself.
- Keep `MAX_FETCH` and the portal list. Do not add a new search provider.

## Decision rule (fixed before any code change)

- P1 (part 1): the red tests pass after the fix; no other frontend test changes its expectation.
- R1 (all fixture cases, old and new): 0 wrong links; every new positive case gives its expected level and URL; cs-01 to cs-23 give the same result as before.
- R4: backend black, ruff, mypy gate (`apps/backend-py/scripts/mypy_gate.py`, 0 new errors; never run it with `--update`), full pytest; frontend eslint, tsc, vitest, prettier, build.
- R2 (live check, after "Yes, apply it"; the user or the main session runs it on about 15 MyCareersFuture jobs): 0 wrong-company links; exact or careers-page links for at least half of the jobs. Report also the count for the jobs that are not posted by a recruitment agency.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Workflow and guardrails

- Work on the branch `task/company-site-r2` in the main checkout. Do not make a clone or a worktree. Do not make a new `.venv` or `node_modules`. Run WSL commands through script files.
- Test first for each change. Commit only the files the change names; never `git add -A`.
- Apply to `main` only after the user says "Yes, apply it"; push only after a separate approval.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. Never sign in, enter passwords, or solve CAPTCHAs.
- Documentation in ASD-STE100 Simplified Technical English, with a mermaid diagram, no emojis, and no full host paths (a CI test enforces this). Update `docs/usage.md` only when the user-visible behaviour changes.
- Dry run stays the default; nothing submits a form for the user. Do not make LinkedIn auto-submit reachable.
- Out of scope: DuckDuckGo blocks automated searches today (HTTP 202 seen on 2026-12-08). Tavily is used when its key is set. Do not change the search provider in this task; write what you see in `notes.md`.
- Record the results in `notes.md` and tick the criteria in `task.md`.
