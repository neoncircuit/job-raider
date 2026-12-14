# Notes: Senior Titles Stay Out of Fresh Graduate Results

```mermaid
flowchart LR
    B[Brief 2026-12-13] --> A[Attempt by Cursor or opencode]
    A --> R[Review and rescore check]
    R --> L[Live digest check]
```

## Findings (2026-12-13, brief)
- Source: the n8n digest of 2026-12-12 (fresh graduate mode on in the workflow Settings). First job "Staff/Principal Full-Stack AI Engineer", score 91. "Senior/Staff Staff AI Engineer, SMAI Enablement", score 78.
- The MyCareersFuture API gives both jobs `positionLevels` "Junior Executive" and `minimumYearsExperience` 5. A plain "Full Stack Developer" job in the same digest has "Professional" and 3.
- "Junior Executive" maps to Entry Level (scoring-calibration C2). `is_senior_role()` reads the title only for no level or Mid Level (C1b), so a stated Entry Level wins over "Staff" and "Principal".
- The years cap reads only years written in the posting text (project-scoring change F), so the form field value 5 does not cap these jobs.
- Earlier decisions to keep: "Lead Generation Analyst" at Entry Level is not capped; Mid Level jobs stay in fresh graduate results (2026-11-16).
- Known edge, not in scope: "Staff Accountant" is an entry title in some countries; with this change, an Entry Level "Staff Accountant" is capped. The rescore title list shows if this occurs in the saved jobs.

## Attempt (2026-12-14)

Branch `task/fresh-grad-seniority`. Not committed or pushed unless the user asks.

### Code

- `apps/backend-py/src/scoring/matcher.py`: `STRONG_SENIOR_TITLE_RE`, `title_has_strong_senior_word()`, and `is_senior_role()` caps Entry Level jobs when the title has senior, sr, staff, principal, head, or director. Lead is not a strong word.
- `apps/backend-py/tests/unit/test_fresh_grad_seniority.py`: eight parametrized cases in `test_strong_senior_title_on_entry_level`.
- `CHANGELOG.md`: Unreleased bullet.
- Rescore script: `~/scratch/seniority/rescore.py` (not in the repository).

No change in `docs/`: no page described the old Entry Level senior-title exception.

### Tests

Red first: 4 failed, 4 passed in the new parametrized cases (Entry Level staff/senior titles scored 88 and passed).

Green: `test_fresh_grad_seniority.py` 36 passed.

### Checks

| Check | Result |
|---|---|
| black --check | pass |
| ruff | pass |
| mypy gate | 0 new errors |
| pytest | 2912 passed |

### Ranking (`python main.py eval ranking`, heuristic)

| Profile | Metric | Before | After |
|---|---|---:|---:|
| fresh_ml | NDCG@10 | 0.9455 | 0.9455 |
| fresh_ml | recall@10 | 0.875 | 0.875 |
| mid_backend | NDCG@10 | 0.8685 | 0.8685 |
| mid_backend | recall@10 | 0.6364 | 0.6364 |

BM25 metrics are unchanged as well. Dataset SHA-256 unchanged.

### Rescore (520 saved jobs, active profile, fresh graduate mode)

| Measure | Value |
|---|---:|
| Passed before | 133 |
| Passed after | 131 |
| Mid Level, plain title, passed before | 69 |
| Mid Level, plain title, passed after | 69 |

Jobs that changed (score and pass state):

| Title | Level | Old score | New score | Old pass | New pass |
|---|---|---:|---:|---|---|
| Staff/Principal Full-Stack AI Engineer | Entry Level | 91 | 35 | yes | no |
| Senior/Staff Staff AI Engineer, SMAI Enablement | Entry Level | 78 | 35 | yes | no |

Rule (a): both digest jobs are in the catalog; capped and do not pass. Rule (b): only these two jobs changed; both are Entry Level with a strong senior word. Rule (c): Mid Level plain-title pass count unchanged.

## Live check (2026-12-14)
- Backend started 11:06 from main d6de10e. Manual run of the n8n workflow; the digest arrived with 10 jobs, scores 72 to 86.
- Titles: Forward Deployed Software Engineer; AI Engineer; Full Stack AI Engineer; Full Stack Developer; Software Engineer II, Intranet & Fleet Software; Software Engineer (Full Stack); AI Engineer (Graduate); Data Engineer; Full Stack Developer (Graduate); Software Engineer II, DevOps / Infrastructure. None has Senior, Sr, Staff, Principal, Head, or Director. Result: pass.
- Seen in passing, not in scope: all 10 jobs come from Greenhouse boards, and the company shows as the board slug in lower case ("temus", "simplifynext", "amperesand").

## Blockers / Questions
- None.
