# Task: Job-title target keywords from the CV

## Goal
Make the profile target keywords a short list of job titles that real postings use, made from the uploaded CV. "Use profile targets" on the Pipeline page and the profile filter then search and filter with titles, not CV topics.

```mermaid
flowchart LR
    CV[uploaded CV, parsed profile] --> S[target suggestion: LLM plus title check]
    S --> P[Profile page: Suggest from CV, user edits and saves]
    P --> T[profile targets]
    T --> U[Pipeline: Use profile targets]
    T --> F[profile filter stage]
```

## Constraints & Context
- Live finding (2026-12-01): the parser stored `Computer Science`, `AI Systems`, `Backend Development`, `Agent Memory Pipelines`. The prompt in `resume_parser.py` (line 452) already asks for job titles, but the local model returned topics. "Computer Science Graduate" matched 0 jobs in every run.
- Best real matches in `run_f4ac8392dc1d`: "Software Engineer" (26), "LLM" (56), "Data Engineer" (8), "Data Analyst" (6). "AI" alone was too broad (166 of 182 jobs, mostly senior).
- Nothing changes the saved targets without the user's OK.
- Local model first (Ollama). No new paid API.
- Mid Level jobs must stay in fresh graduate results.

## Acceptance Criteria
- [x] Plan checked by the user.
- [x] Target suggestion returns 5 to 8 job titles, checked by a title rule, with a fallback from skills when the model output fails the rule. (Changed after live check 1: titles must come from a fixed list of 29 common job titles.)
- [x] Upload uses the same suggestion code for `target_job.keywords`.
- [x] Profile page has "Suggest from CV": it shows suggestions, the user edits them, and nothing is saved until the user saves.
- [x] Tests with recorded model replies, and one check with the user's CV on the local model (titles reported, no CV text in the repo).
- [x] Usage guide updated; CI passes; folder archived (2026-12-02).

## Status
`done`
