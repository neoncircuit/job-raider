# Scratchpad & Notes

## Observations
- 2026-12-01: the stored profile targets came from the CV parser at upload (2026-11-29): `Computer Science`, `AI Systems`, `Backend Development`, `Agent Memory Pipelines`. These are CV topics, not job titles.
- The profile filter keeps a job that matches a target keyword or a profile skill. It removed 114 of 182 jobs in `run_f4ac8392dc1d`.

## Attempted Approaches
- None yet. Brief in `handoff.md`.

## Blockers / Questions
- None.

## Review (2026-12-02)

Profile target keywords are now job titles that postings use. "Suggest from CV" on the Profile page fills them, the user edits and saves, and "Use profile targets" on the Pipeline page copies them into the run.

```mermaid
flowchart LR
    P[parsed CV profile] --> M[local model picks from 29 common titles]
    M --> C{3 or more on the list?}
    C -- yes --> S[suggestions]
    C -- no --> F[skills fallback, list titles only]
    F --> S
    S --> E[user edits and saves on Profile]
    E --> U[Pipeline: Use profile targets]
```

Commits: 6b5f3cc (Cursor's work with the whole-word fallback fix), 82e6e2b (fixed title list after live check 1).

Live run `run_89327aac3ba8` with the saved titles (Software Engineer, Backend Developer, AI Engineer, LLM Engineer, Data Engineer, Data Analyst, Full Stack Developer), against `run_f4ac8392dc1d` with the hand-typed keywords:
- Kept by the source: 74 (was 182).
- Removed by the profile filter for no keyword match: 0 (was 114).
- Scored 50 or more: 33 (was 8). 60 or more: 24 (was 2). Top score: 84 (was 68).
- Part of the gain comes from board rotation: CSIT, Binance and AvePoint were read in this run.

Open items, not part of this task:
- "LLM Engineer" found 0 jobs. "Machine Learning Engineer" is on the list and may match more.
- Suggestions vary a little between clicks (the model runs at temperature 0.2). Temperature 0 would make them repeatable.
- The Pipeline page does not say that "Use profile targets" copies the saved Job Targets from the Profile page. One line with a link would make this clear.
- Two Lever boards (Palantir, Portcast) timed out in this run; this was a temporary problem on Lever's side.

Distillation: no new permanent rule for `docs/`.
