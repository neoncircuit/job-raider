# Notes: misattribution-rewrite

## Observations
- 2026-12-04: letter-overclaim measure: 4 of 5 first-draft misattributions survived the full rewrite.
- 2026-12-04: live letter: a solo hackathon project was placed at a former employer. The check flagged it and the letter was marked "Major issues", but the rewrite did not fix it. The user confirmed the project has no link to that employer, so the flag was correct.

## Attempted Approaches
- 2026-12-04: named critique plus a checked sentence repair (branch `task/misattribution-rewrite`).

## Results
- Measure set: 68 first drafts with a misattribution (backend 34, ml 21, grad 13).
- Old path (full rewrite only): 22 of 68 fixed (32.4%).
- New path (named critique, then sentence repair): 31 of 68 fixed (45.6%). New hard-fail issues: 3 of 68 (4.4%).
- The fixed rule (at least 70% fixed) failed. No tuning was done after the run.
- The user approved the merge as a partial improvement. The task stays open.
- Some fixture flags are hard to judge, because project and employer texts overlap (for example, a FastAPI project and an employer that also built FastAPI services). Review the fixture before a new attempt.

## Blockers / Questions
- None.
