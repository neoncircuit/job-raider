# Scratchpad & Notes

## Observations
- 2026-12-02: all three items came from the user's tests on this day (letter live check, Suggest from CV, Pipeline toggle).
- Cover letters on the Jobs page are not saved: a page reload clears them. Saving them is a separate decision and is not in this task.

## Attempted Approaches
- None yet. Brief for opencode in `handoff.md`.

## Blockers / Questions
- None.

## Review (2026-12-03)

Commit 0633214 (opencode; no reviewer changes). Live check by the user (2026-12-03): "Generate again" wrote a second letter for the same job; "Suggest from CV" gave the same list on two clicks. The help line under "Use profile targets" is covered by tests; the user did not report on it.

```mermaid
flowchart LR
    G[Generate again] --> L[second letter, old one kept until it arrives]
    S[Suggest from CV, temperature 0] --> R[same list each click]
    H[help line] --> P[Profile link]
```

Open items, not part of this task:
- Cover letters on the Jobs page are not saved; a page reload clears them.
- "Suggest from CV" still suggests DevOps Engineer and QA Engineer for this profile. The user edits the list before saving.

Distillation: no new permanent rule for `docs/`.
