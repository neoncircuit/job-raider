# Handoff: Senior Titles Stay Out of Fresh Graduate Results

Read `task.md` first. Work on the branch `task/fresh-grad-seniority`. Do not make a clone or a worktree. Commit only the files that this handoff names. Never use `git add -A`.

```mermaid
flowchart LR
    T[D0 red tests] --> C[D1 is_senior_role]
    C --> D[D2 docs and CHANGELOG]
    D --> R[D3 checks, ranking suite, rescore]
    R --> N[Report in notes.md]
```

## Steps

1. D0, tests first. Add the cases below to `apps/backend-py/tests/unit/test_fresh_grad_seniority.py`. Run them and record in `notes.md` which fail before the change.
2. D1, `apps/backend-py/src/scoring/matcher.py`:
   - Add a named pattern for the strong senior words: `senior`, `sr`, `staff`, `principal`, `head`, `director` (whole words, any case). Keep `SENIOR_TITLE_RE` (with `lead`) for the none and Mid Level cases.
   - In `is_senior_role()`: a stated Entry Level job is a senior role when its title has a strong senior word. "Lead" alone does not cap an Entry Level job.
   - Internship level does not change.
   - Update the docstring. Use a docstring and type hints for each new helper.
3. D2, documentation. Add a CHANGELOG line under Unreleased. If `docs/` describes the senior cap (search for "senior title"), update that text.
4. D3, checks and measurements:
   - Backend: black, ruff, `scripts/mypy_gate.py` (never `--update`), full pytest.
   - Ranking suite before and after: `python main.py eval ranking` from `apps/backend-py`. Record NDCG@10 and recall@10 of each profile.
   - Rescore: write a script in `~/scratch/seniority/`, not in the repository. Load the saved jobs from the app's job store, score them with `JobMatcher(fresh_grad_mode=True)` and the saved profile, once with the old `is_senior_role` and once with the new one (for example, keep a copy of the old function in the script and patch it in). No model calls, no scraping. Report:
     - total jobs, passed before, passed after;
     - for each job whose score or pass state changed: title, stated level, old score, new score;
     - the passed count of jobs with a stated Mid Level and no senior title word, before and after;
     - whether the two jobs in rule (a) are in the saved jobs, and their new state.
   - Do not print the profile, the CV, or any value from an env file.

## Tests (made-up company names)

Use `job_with(sample_job_listing, ...)` as the existing tests do. Pass `requirements=[]` so that the years cap of the sample does not hide the result.

| Title | Stated level | Expected in fresh graduate mode |
|---|---|---|
| "Staff/Principal Full-Stack AI Engineer" | Entry | capped, does not pass |
| "Senior/Staff Staff AI Engineer, SMAI Enablement" | Entry | capped, does not pass |
| "Sr. Backend Developer" | Entry | capped, does not pass |
| "Head of Data" | Entry | capped, does not pass |
| "Lead Generation Analyst" | Entry | full score (existing guard) |
| "Software Engineer (Fresh Graduate)" | Entry | full score |
| "Software Engineer (Backend Development)" | Mid | full score (existing guard) |
| "Staff/Principal Full-Stack AI Engineer" | Entry, standard mode | not capped |

## Report

Write the results in `tasks/archive/fresh-grad-seniority/notes.md`, under a section named for the attempt. Include the red and green test counts, the check results, the ranking numbers before and after, and the rescore numbers and titles. If a rule of `task.md` fails, report the numbers and stop; do not tune after the run.
