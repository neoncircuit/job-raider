# Task: Usability follow-ups before daily use

## Goal
Remove three small problems that the user met while testing: a cover letter cannot be written again from the job details, "Suggest from CV" gives a different list on each click, and the "Use profile targets" switch does not say where its keywords come from.

```mermaid
flowchart LR
    A[Job details: Generate again] --> L[new letter replaces the shown letter]
    B[Suggest from CV: temperature 0] --> S[same list for the same CV]
    C[Use profile targets: help line with Profile link] --> U[user knows to edit Job Targets on Profile]
```

## Constraints & Context
- Cover letters on the Jobs page are kept only in the browser query cache (`use-jobs.ts`, `coverLetterKey`). The backend route `POST /jobs/{job_id}/cover-letter` always writes a new letter. When a letter is shown, the "Generate Cover Letter" button is hidden, so the user cannot try again without a page reload (found 2026-12-02 during the letter live check).
- "Suggest from CV" returned two different lists for the same profile (2026-12-02). `target_titles.py` calls the model with temperature 0.2.
- The user did not know that "Use profile targets" copies the saved Job Targets from the Profile page (2026-12-02).
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.

## Acceptance Criteria
- [x] Plan checked by the user.
- [x] Job details: a "Generate again" button on a shown letter writes a new letter and replaces it.
- [x] Suggest from CV: temperature 0.
- [x] Pipeline page and Jobs search bar: a help line under "Use profile targets" with a Profile link.
- [x] Red tests first; frontend and backend checks pass on a scratch clone; applied after "Yes, apply it" (0633214).
- [x] Live check by the user; pushed after approval; CI passes; folder archived (2026-12-03).

## Status
`done`
