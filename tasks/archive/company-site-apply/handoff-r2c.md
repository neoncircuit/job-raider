# Hand-over: Company Site Finder, Main Domain Label (R2c)

For the coding agent, after `handoff-r2b.md`. Work on the same branch, `task/company-site-r2`, in the main checkout. The workflow and guardrails of `handoff-r2.md` apply.

## Review finding (2026-12-08)

The R2b change is accepted: the six job-board hosts from the review are rejected, and the finder, cache, and route tests pass (75). One gap is left. `_is_narrow_company_domain` compares every host label (`_host_labels`), so a subdomain or the domain ending can match the first company word. Probe on commit 7f1b947 (made-up hosts):

| Company | Host | Result today |
|---|---|---|
| Singapore Telecommunications | `singapore.jobboard.example/careers` (city subdomain of a job board) | narrow match |
| Asia Pacific Analytics | `careers.hiring.asia/jobs` ("asia" is only the ending) | narrow match |

Only the page-title check stops these pages. A job-board page with the title "Singapore Telecommunications jobs" passes it, and the URL has a careers word, so the result is a careers-page link to a job board: a wrong link.

```mermaid
flowchart LR
    U[Result URL] --> M[Main label: the label before the public suffix]
    M --> N{Initials, first word, or prefix plus first word?}
    N -- yes --> T[Page-title check, as today]
    N -- no --> X[Skip: not an ATS or company domain]
```

## Changes

1. Red test first: add the fixture cases below, with labels, before the finder change. Run the tests and see the new cases fail.
2. The narrow matches (initials, first word, hiring prefix plus first word) compare only the main label of the host: the label just before the public suffix. Examples: `nit` in `careers.nit.edu.sg`, `lifeatlumen` in `www.lifeatlumen.com`, `harbourline` in `jobs.harbourline.com.sg`, `jobboard` in `singapore.jobboard.example`, `hiring` in `careers.hiring.asia`.
3. Do not use `registrable_domain` from `src/generation/company_mission.py` as it is: today it returns `edu.sg` for `careers.nit.edu.sg` (it handles `com.sg`). Either add a small helper in `company_site.py` with a fixed set of two-level suffixes (at least `com.sg`, `edu.sg`, `gov.sg`, `org.sg`, `net.sg`, `co.uk`, `ac.uk`, `com.au`, `edu.au`, `co.jp`, `com.my`, `edu.my`), or fix `registrable_domain` with tests for its own callers. Do not add a new dependency.
4. Keep the full-name rule and the ATS rule as they are.

## New fixture cases (labels before code)

| Case | Company | Host and page | Expected |
|---|---|---|---|
| City subdomain of a job board | Singapore Telecommunications Limited | `singapore.jobboard.example/careers`, title "Singapore Telecommunications jobs" | none |
| First word only in the ending | Asia Pacific Analytics Pte Ltd | `careers.hiring.asia/jobs`, title "Asia Pacific Analytics careers" | none |
| Main label under a two-level suffix | Harbourline Automotive Singapore | `jobs.harbourline.com.sg/careers`, title "Careers \| Harbourline Automotive Singapore" | careers |

## Decision rule (fixed before any code change)

- R1: all fixture cases (cs-01 to cs-37 and the new cases): 0 wrong links. cs-01 to cs-37 give the same level and URL as on commit 7f1b947. Each new case gives its expected level.
- R4: backend black, ruff, mypy gate (0 new errors; never `--update`), full pytest; frontend checks only when a frontend file changes.
- If a rule fails, report the numbers and stop; do not tune after the run.
- R2 (live check) stays as in `handoff-r2.md`, after "Yes, apply it".

Record the results in `notes.md`, and tick the R2c criterion in `task.md`.
