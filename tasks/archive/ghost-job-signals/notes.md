# Notes: Ghost Job Signals

## Observations
- 2026-11-29: Live probe of `https://api.mycareersfuture.gov.sg/v2/jobs` (search "software engineer", 100 rows, sorted by newest posting date). The probe printed field names and counts only.
  - Metadata fields on every row: `originalPostingDate`, `newPostingDate`, `repostCount`, `totalNumberJobApplication`, `totalNumberOfView`, `isPostedOnBehalf`, `editCount`, `expiryDate`, `emailRecipient`, and others.
  - Reposted (original date differs from new date): 17 of 100. `repostCount`: 0 for 83 rows, 1 for 13, 2 for 4.
  - Age by original date: median 3 days, maximum 130 days; 13 rows above 30 days, 6 rows above 60 days.
- The scraper uses `newPostingDate` first for `posted_date` (`mycareersfuture_scraper.py:360`). The lifecycle, the dedupe, and `days_since_posted` read `posted_date`, so the new age goes into separate fields.

```mermaid
flowchart LR
    P[Probe: public API, 100 rows] --> F[Fields confirmed on every row]
    F --> D[Plan: keep posted_date, add original date and repost count]
```

- `JobFilter.should_reject` (`src/scoring/filter.py:456`) drops postings with `days_since_posted > 60`, from `posted_date`. This task does not change `posted_date`, so that rule does not change.

## Results on the scratch clone (2026-11-29)

```mermaid
flowchart LR
    R[Red: 15 tests fail] --> B[Build G1 to G5]
    B --> G[Green: 18 backend, 3 card tests]
    G --> C[Full checks and ranking eval]
```

- Red run: 14 of the 18 new backend tests failed, and 1 of the 3 new card tests failed. The others are guards that pass by design before the change: the email recipient is not kept, `posted_date` is unchanged, the score is the same (2 modes), and no card badge shows when the values are missing or the job is not stale.
- E1 and E2: all scraper and `posting_signals` cases pass (30 days not stale, 31 days stale, original date wins, posted date only, no dates, future date, aware datetime, original date that cannot be parsed).
- E3: the ranking eval pins are unchanged: heuristic `fresh_ml` 0.9455 / 0.875, `mid_backend` 0.8685 / 0.6364. The score test gives the same score with and without the age values, in fresh graduate mode and in standard mode.
- E4 on the clone: black, ruff, mypy gate (177 known, 0 new), pytest 2626 passed; vitest 416 passed, eslint, tsc, prettier, build pass. The Playwright suites run in CI. No new route, so the E2E mock and the demo handlers need no change.
- `open_days` reuses `days_since_posted` in `src/scrapers/listing_lifecycle.py`.

## Live run E5 (2026-11-29, `run_816f00bb1a16`)

Settings: Discover, MyCareersFuture only, Singapore, fresh graduate scoring on.

- Scored 62, passed 30 (at or above 50). Removed: 3 no keyword match, 3 internships.
- `possibly_stale` 7 and `reposted` 7 of the 62 scored jobs. In the 30-job shortlist, 3 jobs have the labels.
- The 3 shortlist jobs, compared with the public MyCareersFuture API (dates read on 2026-11-29):

| Job | Card | API original date | API new date | API reposts |
|---|---|---|---|---|
| Digital Transformation & HR Systems Specialist (D L Resources) | Open 150 days, Reposted 2x | 2026-07-02 (150 days) | 2026-11-11 | 2 |
| Research Assistant, Smart Systems Institute (NUS) | Open 82 days, Reposted 1x | 2026-09-08 (82 days) | 2026-11-16 | 1 |
| AI & Robotics Systems Engineer (dConstruct Robotics) | Open 82 days, Reposted 2x | 2026-09-08 (82 days) | 2026-11-12 | 2 |

- All 3 match. Without this task, the cards would show these jobs as posted 13 to 18 days ago.
- The user's check on the Jobs page: the NUS Research Assistant card shows "Open 82 days" and "Reposted 1x".
- The run settings were checked after the user asked (see `docs/lessons.md`, "Live runs: check the settings"): Discover, MyCareersFuture only, Singapore, minimum score 50 (fresh graduate scoring on), RAG off. The keyword "Computer Science Graduate" found 0 jobs.
- Pushed with the other commits on 2026-11-29; CI run 46172415827 passed.
- All 30 shortlist jobs have `open_days`.
- Other open checks from the same run: MSI Global "Software Engineer (Backend Development)" shows `required_years` 1 and `required_years_max` 5 ("1-5 yrs"). `required_years_at_or_above_5` 20, `fresh_grad_friendly` 1.

## Attempted Approaches
- Prettier changed the layout of the backend fixture `search_page.json` when it was given that file. The backend fixture is not in the frontend Prettier check, so the file was restored and only the four new fields were added.

## Blockers / Questions
- Choices C1 to C4: the user chose the recommended options on 2026-11-29.
- Applied to `main` on 2026-11-29 after "Yes, apply it". Checks on `main`: black, ruff, mypy gate (0 new), pytest 2649 passed; vitest 416 passed, eslint, tsc, prettier, build pass; ranking pins unchanged.
- Next: the live run (E5). The user opens two or three "Open N days" jobs on MyCareersFuture and confirms the age. Then the push, after separate approval.
