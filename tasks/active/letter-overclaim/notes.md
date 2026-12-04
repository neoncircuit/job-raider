# Notes: letter-overclaim

## Observations
- 2026-12-04: the demo letter (seed run 5, score 94, approve) has "deploying models into production". The validator flagged it as a hard ungrounded sentence (`hard_ungrounded: 1`, penalty 10), but `UNGROUNDED_CLAIMS` is not a hard-fail issue, so no rewrite ran.
- The pipeline stage saves a letter unless it has a hard-fail issue, so these letters were saved.
- The writer suite does not run the grounding rewrite. The rewrite effect needs its own measure.
- This is the first task on the task branch workflow (`tasks/index.md`, Agent workspace).

## Attempted Approaches
- None yet.

## Blockers / Questions
- None.
