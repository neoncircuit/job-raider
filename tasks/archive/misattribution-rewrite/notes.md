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

## Attempt 2 diagnosis (2026-12-07)
- Scratch script `~/scratch/misattribution/diag_misattribution.py` saved each flagged draft, its findings with the rule kind, the rewrite, the repair counts and the final text (`~/scratch/misattribution/diag/rows.jsonl`, about 430 KB).
- Run it with `python -P`: an old scratch file `inspect.py` in that folder hides the standard `inspect` module.
- The numbers and the root cause are in `task.md`, section Attempt 2.
- During the run, `wsl.exe` calls timed out for some minutes while Ollama and the run were loaded. Files stayed readable through the network share.

## Blockers / Questions
- None.

## Attempt 2 results (2026-12-07)
Branch `task/misattribution-paragraph`. Scratch files: `~/scratch/misattribution/tool/measure2.py`, output in `~/scratch/misattribution/a2/`.

| Arm | Misattributed drafts | Fixed | New hard-fail letters | Final letters misattributed | Drafts with another hard-fail issue |
|---|---:|---:|---:|---:|---:|
| A (`main`) | 73 | 39 (53.4%) | 3 (4.1%) | 34 of 130 | 40 of 130 (30.8%) |
| B (branch) | 71 | 60 (84.5%) | 3 (4.2%) | 11 of 130 | 50 of 130 (38.5%) |

- Rule 1 (at least 70% fixed): passed. Rule 2 (no more than 10% new hard-fail): passed. Rule 3 (another hard-fail issue no more than arm A plus 5 points, limit 35.8%): failed.
- Other hard-fail issues in drafts, arm A then arm B: unsupported overclaim 27 and 27, analogical claim 17 and 24, fabricated experience 1 and 4, inflated duration 1 and 2. Average draft length 232 and 236 words, 5.9 paragraphs in both.
- The share of misattributed drafts did not drop (73 and 71). So the writer rule (B1) had no measured effect on misattribution in drafts. B1 is the only part that changes the draft. The repair (B2 and B3) made the fix share rise.
- The difference of 10 drafts is about 1.3 standard deviations for two runs of 130 drafts, so it can be noise. The rule was fixed before the run, so it counts as a failure. No tuning was done after the run.

## Closure (2026-12-11)

```mermaid
flowchart LR
    A1[Attempt 1: sentence repair, rule failed] --> M1[Merged as partial improvement]
    A2[Attempt 2b: paragraph repair, rule passed] --> M2[On main]
    L[Live failure 2026-12-05: at project] --> D[misattribution-detect flags it]
    M2 --> C[Live letter 2026-12-11: no misattribution]
    D --> C
```

- The user closed the task on 2026-12-11.
- Attempt 2b (paragraph repair) is on main as cda8298 and 83a5ac7. Its fixed rule passed: 55 of 68 fixed (80.9%), 3 of 68 with a new hard-fail issue.
- The live failure of 2026-12-05 was a project written as a workplace ("at <project>"). The detector did not flag that wording, so the repair could not fix it. `tasks/archive/misattribution-detect/` adds that flag. Its repair replay fixed 27 of 27 tries.
- Live letter on 2026-12-11 (main at 7e76493): no misattribution finding. Details are in `tasks/archive/misattribution-detect/notes.md`, Live check.
