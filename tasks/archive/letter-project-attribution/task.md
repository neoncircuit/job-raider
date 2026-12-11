# Task: Cover letters must not place projects at an employer

## Goal
A cover letter must not say that a personal or academic project was done at, during, or for an employer (for example "During my internship at Acme, I built Project X") unless the project's own text names that employer. The writer prompt states the rule, and a grounding check finds the error and sends the letter to the existing grounding rewrite.

```mermaid
flowchart LR
    P[profile context: projects labelled personal or academic] --> W[writer]
    W --> V[validator: project-employer check]
    V -- flag --> R[existing grounding rewrite]
    V -- no flag --> L[letter]
    R --> L
```

## Constraints & Context
- Seen in both demo seed runs (2026-11-16, `tasks/archive/project-scoring/notes.md`). The user plans to send real letters, so this error would reach employers.
- Cause (code reading, 2026-12-02): `_prepare_profile_context` in `cover_letter_writer.py` lists "Work Experience" and "Projects" with no statement that projects are separate from jobs. `_COVER_LETTER_RULES` and `_CLASSIC_COVER_LETTER_RULES` have no attribution rule. No validator check covers a real project placed at a real employer (the employer check only flags employers that the profile lacks).
- Do not read saved letters in any `data/` folder. Tests use made-up profiles and letters.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.

## Acceptance Criteria
- [x] Plan checked by the user.
- [x] Prompt: projects labelled as personal or academic work in the profile context; one attribution rule in both rule sets.
- [x] Check: a sentence that names a profile project and a profile employer (or "internship" or "intern") is flagged when the project's own text does not name that employer; the flag is a new grounding issue and is in the grounding rewrite critique.
- [x] Red tests first; full backend checks pass on a scratch clone; applied after "Yes, apply it" (fb008af).
- [x] Live check 1 found three gaps (paragraph scope, target company, bracketed employer names) and em dashes. Second brief: these fixed, red tests first, checks pass, applied (c5c2e35).
- [x] Live check by the user: letters for 2 or 3 shortlisted jobs, read for this error and for em dashes (2026-12-03: two letters for one job, no project placed at an employer or the target company, no em dash).
- [x] Pushed after approval; CI passes; folder archived (2026-12-03).

## Status
`done`
