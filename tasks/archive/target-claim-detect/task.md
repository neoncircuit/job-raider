# Task: Target-Company Rule Flags Only Claims of Past Work

## Goal
The target-company rule of `flag_project_employer_misattribution` must flag a project only when the letter says that the project work was done at or for the company that receives the letter. A sentence that links a project to the target company's needs ("relevant to the work at <company>", "like those used at <company>") must not be flagged.

## Problem
- The rule flags "at <target>" or "for <target>" in any sentence that names a project. The earlier task `tasks/archive/misattribution-detect/` removed one false-alarm pattern (a role word before "at" or "for").
- In the 780 saved letters of attempt 3 (drafts and final letters), the rule fires on 44 distinct sentences. None of the 44 says that the project was done at the target company. Examples (made-up fixture names):
  - "... directly relevant to the work you will be doing at Quartz Orchard Systems."
  - "... ensure data integrity in systems like those used at Fieldnote Education."
  - "... a skill set critical for Glasswater Clinic in managing decision support systems."
- Cost: a finding is a hard-fail issue. 40 of 780 drafts have a target finding, and in 20 of them it is the only hard-fail issue. Those 20 drafts get a full model rewrite and a "Major issues" status for a false alarm.

```mermaid
flowchart TD
    S[Sentence names a profile project] --> T{"at/for + target company?"}
    T -- no --> Z[No target finding]
    T -- yes --> C{"Clause states past work: I + past verb, or a workplace opener such as 'At <target>, I built'?"}
    C -- no, relevance or future wording --> Z
    C -- yes --> F[Target finding, as today]
```

## Plan
The steps are in `handoff.md` (D1 to D3).

## Constraints & Context
- Change only the target-company rule. The employer rules, the intern rule, the paragraph carry, the workplace rule (`project_as_workplace`) and the repair do not change.
- The real claims that the tests protect stay flagged: "I developed an offline search system at Target Corp through Project Atlas.", "I built Project Atlas for Target Corp.", "I built Campus Queue for Copperline Transit.".
- Made-up names only in tests and documentation. Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder.
- Never run `scripts/mypy_gate.py --update`.

## Acceptance Criteria
- [x] Red tests first, made-up names only (cases in `handoff.md`); see the new negative cases fail before the change. (2026-12-13: 7 relevance lines flagged before the change; see notes.md.)
- [x] Grounding suites, both datasets: `micro.recall` does not drop, `sentence.false_negatives` does not rise, `clean_false_positive_rate` does not rise. (2026-12-13: unchanged on default and holdout.)
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest. (2026-12-13: 2885 passed.)
- [x] Reviewer, rescore (2026-12-13: (a) 0 of 44, (b) 0 of 698 lost, (c) 0 new; see notes.md) (no model calls) of the 780 saved letters, drafts and final letters, old detector against new. Fixed rule: (a) at most 2 of the 44 listed sentences (`~/scratch/misdetect/target_alarms.jsonl`) still give a target finding; (b) every finding that is not a target finding is still found, with the same kind; (c) no new target finding appears.
- [x] (2026-12-13: the live letter had no project sentence tied to the target company and no misattribution finding; see notes.md) The user generates one letter and pastes the "Copy results" output; no target-company finding on a sentence that links a project to the company's needs, or the letter has no such sentence.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Status
`done` (2026-12-13, merged to main as fb42de0, pushed with 55a1a42, CI green; live check passed)
