# Task: Ghost Job Signals (Posting Age and Reposts)

## Goal
Show on each job card how long the job has really been open and how many times the employer reposted it. Mark a job that has been open for more than 30 days as "possibly stale", so that the user can choose to spend less time on it. The mark is information only. It does not drop a job and it does not change a score.

## Context (2026-11-29)
- Source: a Forbes article on ghost jobs and fake jobs (shared by the user on 2026-11-29). Tip 3: "positions listed for more than 30 days without updates may be suspicious or lead nowhere".
- Fake jobs are already covered: `src/scoring/scam_detector.py` (payment, contact apps, vague description, salary, company checks) and the pipeline `scam_action` (drop or flag). This task does not change the scam detector.
- Ghost jobs are not covered. `src/scrapers/mycareersfuture_scraper.py:360` sets `posted_date` from `newPostingDate` before `originalPostingDate`. A repost resets `newPostingDate`, so a job first posted months ago looks new, and the original date is discarded.
- `posted_date` also drives other code: `src/scrapers/listing_lifecycle.py` (active or expired), the dedupe in `src/scrapers/storage.py` (keeps the most recent posting), and `days_since_posted` in `src/models/job_listing.py`. So this task does not change `posted_date`. It adds new fields.
- Live probe of the public MyCareersFuture API on 2026-11-29 (100 newest "software engineer" jobs; the probe read field names and counts only). Every row has `originalPostingDate`, `newPostingDate`, `repostCount`, `totalNumberJobApplication`, and `totalNumberOfView`. Results: 17 of 100 reposted (`repostCount` 1: 13, 2: 4); age by original date: median 3 days, maximum 130 days, 13 jobs above 30 days, 6 jobs above 60 days. The sample is sorted by newest posting date, so a full run has a larger share of old jobs.
- The rows also have `metadata.emailRecipient` (contact data). The scraper must not keep it.
- The other sources (JobStreet `listingDate`, Careers@Gov `startDate`, LinkedIn, JSearch) give one date only and no repost count. For them the age comes from `posted_date`, and no repost value is shown.
- The job card is `apps/frontend-ts/src/components/jobs/job-list-item.tsx` (badges: source, Remote, Applied Elsewhere, Expired, Scraped today, Applied, score, required years, Fresh grad friendly). Card data comes from `serialize_listing` in `src/pipeline/shortlist.py`.

```mermaid
flowchart TD
    A[MyCareersFuture row] --> B[Scraper: keep originalPostingDate, repostCount, application count]
    B --> C[JobListing.metadata]
    O[Other sources] --> D[posted_date only]
    C --> E[posting_signals: open_days, repost_count, possibly_stale]
    D --> E
    E --> F[serialize_listing: open_days, repost_count, possibly_stale]
    E --> G[score_distribution: possibly_stale count]
    F --> H[Job card badges]
    H --> I{open_days above 30?}
    I -- yes --> J[Badge: Open N days, amber, with tooltip]
    I -- no --> K[No age badge]
    F --> L{repost_count at least 1?}
    L -- yes --> M[Badge: Reposted Nx, neutral]
    E -. no effect .-> S[Score and filters unchanged]
```

## Proposed change (fixed before any code change)

| Part | Change |
|---|---|
| G1 | Scraper: add `mcf_original_posting_date` (ISO date), `mcf_repost_count` (integer), and `mcf_applications` (integer) to `JobListing.metadata`. A missing or non-numeric value gives `None`. `posted_date` does not change. `emailRecipient` and the other contact fields are not kept. |
| G2 | New module `src/scoring/posting_age.py`: `STALE_AFTER_DAYS = 30` and `posting_signals(listing, now) -> PostingSignals(open_days, repost_count, possibly_stale)`. `open_days` comes from `mcf_original_posting_date` when it is present, else from `posted_date`, else `None`. A date in the future gives 0. `possibly_stale` is true only when `open_days > STALE_AFTER_DAYS`. A missing date never gives "possibly stale". |
| G3 | `serialize_listing` adds `open_days`, `repost_count`, and `possibly_stale`. |
| G4 | Frontend: the `JobListing` type gets the three fields. The card shows "Open N days" (amber) when `possibly_stale` is true, with the tooltip "Open for N days. Old postings are often filled or not active." It shows "Reposted Nx" (neutral) when `repost_count` is 1 or more. No badge when the values are missing. |
| G5 | `score_distribution` adds `possibly_stale` and `reposted` counts (numbers only), for the live check. |
| G6 | No change to scores, thresholds, filters, the scam detector, `posted_date`, or the listing lifecycle. |

Choices for the user (recommendation first):
- C1. Effect of "possibly stale": (a) label only (recommended: some real roles stay open for months, for example hard-to-fill or always-open roles, and a wrong drop hides a real job); (b) a small score penalty; (c) a Pipeline option to hide stale jobs.
- C2. Applicant count: (a) keep it in metadata, do not show it yet (recommended: keeps this task small; it can be a later "competition" label); (b) show "N applicants" on the job detail.
- C3. Stale limit: (a) a fixed 30 days in code, from the article (recommended: one value, easy to change later); (b) a Settings field.
- C4. Company-site check as a "real job" signal (article tip 7): (a) not in this task; add it after the company-sites source (step 3 or later), where a job read from the company's own board is confirmed by its source (recommended); (b) use the finder cache now (it has results only for jobs the user clicked).

## Decision rule (fixed before any code change)
- E1. Scraper mapping: the fixture `tests/fixtures/mycareersfuture/search_page.json` gets `repostCount`, `totalNumberJobApplication`, and an `emailRecipient` value (a constructed address). Tests: the three metadata fields are mapped; a row without them gives `None`; no metadata value contains the `emailRecipient` value; `posted_date` is the same as before the change.
- E2. Signals: constructed cases written before the module exists: 30 days (not stale), 31 days (stale), original date older than the new date (age from the original date), only `posted_date` (age from it), no dates (`None`, not stale), a future date (0), and naive and aware datetimes. Every case passes.
- E3. No effect on results: the ranking eval pins do not go down (`fresh_ml` 0.9455 / 0.875, `mid_backend` 0.8685 / 0.6364), and a test shows that the same job gets the same score with and without the new metadata.
- E4. CI checks: backend black, ruff, mypy gate (0 new), full pytest; frontend eslint, tsc, vitest (card badges, including no badge when the values are missing), prettier, build. The Playwright suites run in CI. The E2E mock (default reply `{}`) and the demo handlers need no change, because the fields are optional and no new route is called.
- E5. Live: after the apply, one MyCareersFuture run with the usual settings. Record the `possibly_stale` and `reposted` counts and the passed count. The user opens two or three "Open N days" jobs on MyCareersFuture and confirms that the age is correct, before the push.

If E2 fails, fix the code, not the cases. A case is changed only when the case itself is wrong, with the reason in `notes.md`.

## Steps
1. Plan check by the user, with C1 to C4.
2. Scratch clone with its own `.venv` and `node_modules`. Red tests first (E1, E2, E3, and the card badges), run with `--maxfail=100`.
3. Build G1 to G6 on the clone; green tests.
4. Measure E3; CI checks (E4).
5. "Yes, apply it": apply to `main`, with the same checks on `main`.
6. Live run (E5) and the user's check; push after separate approval; CI; `tasks/todo.md`; archive the folder.

## Constraints & Context
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. The live check reads counts only; the user reads the cards.
- Do not touch the company-sites source files (`src/scrapers/company_sites/`, `tasks/active/company-sites-source/`). Cursor is working on them.
- Commit only the files the change names. Never `git add -A`. Never push without approval.
- Playwright cannot start on this laptop; CI runs the browser suites.

## Acceptance Criteria
- [x] Plan checked by the user, with C1 to C4 chosen (2026-11-29: "Approve, recommended": C1a label only, C2a applicant count kept but not shown, C3a fixed 30 days, C4a company-site check later).
- [x] Red tests: every new behaviour test fails first (15 failed; the 6 guard tests pass by design, see `notes.md`).
- [x] Green tests; E2 and E3 recorded in `notes.md`.
- [x] CI checks pass on the clone (E4).
- [x] Applied to `main` after "Yes, apply it"; the same checks pass on `main` (2026-11-29: pytest 2649, vitest 416, build, ranking pins unchanged).
- [x] Live run (E5) recorded (`run_816f00bb1a16`: 3 labelled shortlist jobs, all ages and repost counts match the MyCareersFuture API). The user saw "Open 82 days, Reposted 1x" on the NUS Research Assistant card (2026-11-29), which matches.
- [x] Pushed after approval (2026-11-29, commit 282ceaf); CI run 46172415827 passes.
- [x] `tasks/todo.md` updated; folder archived (2026-11-29).

## Status
`done`
