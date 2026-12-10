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

## Review (2026-12-04)
- Applied to `main` as 5764edf to ede8f33 (task branch, no clone). CI run 47268847760 passed.
- Writer suite (`qwen2.5:7b`, 1 sample): 12 of 65 first drafts had an unsupported overclaim. Rewrite measure, recounted: 6 of 6 cleared, 0 of 6 new hard-fail issues. The rule passed.
- Live check: a letter generated after apply had no unsupported overclaim. The proofread panel still marked it "Major issues" for a correct project-employer misattribution that the rewrite did not fix. Follow-up: `tasks/archive/misattribution-rewrite/`.
- Open limit: the rewrite measure had only 6 letters.
