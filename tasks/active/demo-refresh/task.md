# Task: Refresh the public demo

## Goal
Bring the public demo (https://neoncircuit.github.io/job-raider/) up to date, so that a person who opens it from an email link sees the current app: job sources and card labels, a letter from the current writer, the company career sites settings, and "Suggest from CV". The user wants to send the link to a contact.

```mermaid
flowchart LR
    F[ranking set fixtures, unchanged] --> S[build_demo_data.py: demo sources, dates, wording]
    S --> R{RAG ran?}
    R -- no --> X[stop with an error]
    R -- yes --> D[seed JSON with current scoring, labels, letter]
    D --> H[demo handlers: sources, settings, suggest]
    H --> B[build:demo, E2E demo tests]
    B --> P[Publish Demo workflow, started by the user]
```

## Constraints & Context
- The demo was last published on 2026-11-07 (Publish Demo run 42364191748, commit 92a99f1). The seed shortlist was rebuilt on 2026-11-16 (c1c74d9).
- What the live demo shows now (checked 2026-12-03): every job source is "other"; no years labels, "Open N days" or "Reposted" labels, and no "Fresh grad friendly" label; "Senior Machine Learning Engineer" scores 68; none of the work since then (company career sites, Settings cards, Suggest from CV, Generate again, the letter fixes).
- Known bug: `scripts/build_demo_data.py` continues when the embedding step fails, with heuristic scores only and no error (`tasks/archive/project-scoring/notes.md`). It must stop.
- The demo is public. It must keep the made-up candidate and `Example` company names. No real CV text, name, or email. Nothing leaves the browser.
- The ranking set fixtures feed the evaluation suites. Do not change them; change the demo copy in the seed script.
- Publishing changes a public site: only the user starts the Publish Demo workflow.

## Acceptance Criteria
- [ ] Plan checked by the user.
- [ ] Seed script stops when the RAG step fails (red test first).
- [ ] Demo jobs have real source names, dates and wording that show the card labels; the seed is rebuilt with the current code.
- [ ] Demo handlers cover the sources list, the company career sites settings, and "Suggest from CV".
- [ ] Demo E2E tests and `check:no-demo` pass; backend and frontend checks pass on a scratch clone; applied after "Yes, apply it".
- [ ] The user reads the demo locally; pushed after approval; the user starts Publish Demo; the live site checked.
- [ ] README "Measured results" checked against the current numbers.

## Status
`in-progress`
