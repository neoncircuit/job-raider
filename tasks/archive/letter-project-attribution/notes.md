# Scratchpad & Notes

## Observations
- 2026-12-02: cause found by code reading. The writer prompt and the profile context do not say that projects are separate from jobs, and no grounding check covers a real project placed at a real employer.
- The frequency in the user's real letters is not known: saved letters are in `data/`, which is not read.

## Attempted Approaches
- None yet. Brief for opencode in `handoff.md`.

## Blockers / Questions
- None.

## Review (2026-12-03)

Cover letters no longer place a personal project at an employer or at the company the letter is for, and they contain no em dashes.

```mermaid
flowchart LR
    P[profile: projects labelled separate] --> W[writer, rule 20 and 21]
    W --> C[check: same sentence, same paragraph, target company, bracketed names]
    C -- flag --> R[existing grounding rewrite]
    W --> D[em dashes removed in code]
```

Commits: fb008af (first fix, opencode plus the reviewer's separation-word fix), c5c2e35 (second fix after live check 1: paragraph scope, target company, bracketed employer names, em dashes, plus the reviewer's target-company and leading-dash fixes).

Live check 2 (2026-12-03, user, two letters for one job): no project placed at an employer or at the target company, no em dash.

Open items, not part of this task (seen in the second letter of live check 2):
- A project was credited with features that seem to belong to another project. The technique check did not stop it.
- Claims that the candidate's tools are "key technologies required by this role", and a comparison of a closed model with open-source models. The analogical claim check did not stop them.
- "deploying" was used although the rules forbid it unless the profile says so.

Distillation: no new permanent rule for `docs/`. Agent hand-off lesson: tell the agent to add its report at the end of `handoff.md` and not to rewrite the file (one agent replaced the whole file on its clone).
