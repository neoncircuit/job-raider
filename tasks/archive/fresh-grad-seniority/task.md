# Task: Senior Titles Stay Out of Fresh Graduate Results

## Goal
In fresh graduate mode, a job with a clear senior title word ("Senior", "Sr", "Staff", "Principal", "Head", "Director") must be capped and must not pass, also when the listing states Entry Level. Mid Level jobs with a plain title stay in the results.

## Problem
- The n8n digest of 2026-12-12 put "Staff/Principal Full-Stack AI Engineer" first with score 91. "Senior/Staff Staff AI Engineer, SMAI Enablement" scored 78.
- MyCareersFuture gives both jobs the position level "Junior Executive". The scraper maps "Junior Executive" to Entry Level (decision C2 of `tasks/archive/scoring-calibration/`).
- `is_senior_role()` in `apps/backend-py/src/scoring/matcher.py` reads the title only when the stated level is none or Mid Level. A stated Entry Level wins over every title word. That rule exists for "Lead Generation Analyst" (a sales job, not a lead role).
- Both jobs state a minimum of 5 years only in the form field. The years cap reads the years in the posting text only (change F), so it does not cap them.

```mermaid
flowchart TD
    J[Job in fresh graduate mode] --> L{Stated level}
    L -- Senior, Lead, Principal, Executive --> CAP[Capped, does not pass]
    L -- none or Mid Level --> W{Senior title word, any of today's list?}
    W -- yes --> CAP
    W -- no --> KEEP[Full score]
    L -- Entry Level --> S{"NEW: strong senior word? senior, sr, staff, principal, head, director"}
    S -- yes --> CAP
    S -- "no, or only 'lead'" --> KEEP
```

## Plan
The steps are in `handoff.md` (D1 to D3).

## Constraints & Context
- Change only `is_senior_role()` and its title words. Do not change the level mapping of the scrapers, the years cap, the internship cap, the weights, or standard mode.
- "Lead" alone does not cap an Entry Level job ("Lead Generation Analyst" stays as it is).
- Mid Level jobs must stay in fresh graduate results (user decision 2026-11-16). A Mid Level job with a plain title must keep its score and pass state.
- `apps/backend-py/src/generation/career_stage.py` has its own `_SENIOR_TITLE_RE` for CV career stage. Do not change it.
- Made-up company names in tests. Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder in this session; the agent that does the work may read the saved jobs for the rescore and reports only counts and job titles.
- Never run `scripts/mypy_gate.py --update`. Keep dry run as the default.

## Acceptance Criteria
- [x] Red tests first (cases in `handoff.md`); the new Entry Level cases fail before the change, the guards pass. (4 failed, 4 passed in the new cases.)
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest. (2912 passed.)
- [x] Ranking suite, heuristic (`python main.py eval ranking`): NDCG@10 and recall@10 of every profile are not lower than before the change. (Unchanged on fresh_ml and mid_backend.)
- [x] (2026-12-14, reviewer rerun: 520 jobs, passed 133 to 131, only the two digest jobs changed, both Entry Level, 91 and 78 to 35; Mid Level plain-title passed 69 to 69) Reviewer, rescore (no model calls, no scraping) of the saved jobs, fresh graduate mode, old `is_senior_role` against new. Fixed rules:
  - (a) "Staff/Principal Full-Stack AI Engineer" and "Senior/Staff Staff AI Engineer, SMAI Enablement" are capped and do not pass, if they are in the saved jobs.
  - (b) Every job whose score or pass state changes states Entry Level and has a strong senior word in its title. No other job changes.
  - (c) The number of passed jobs with a stated Mid Level and no senior title word does not change.
  - (d) The report lists the title of every changed job, so the user can judge each one.
- [x] (2026-12-14: manual digest run, 10 jobs, scores 72 to 86, no title with Senior, Sr, Staff, Principal, Head, or Director; see notes.md) Live check by the user: the next digest (scheduled or a manual run) has no title with "Senior", "Sr", "Staff", "Principal", "Head", or "Director".
- If a rule fails, report the numbers and stop; do not tune after the run.

## Status
`done` (2026-12-14: merged to main as d6de10e, CI green; live digest check passed)
