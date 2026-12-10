# Task: Misattribution Detection Gaps

## Goal
Make the project-employer misattribution check catch a project that the letter writes as a workplace ("At Finch Classifier, I applied ..."), and stop the false alarm on the target role ("the Product Engineer role at Copperline Transit"). Then the existing rewrite and repair can fix the real cases.

## Constraints & Context
- Live letter (2026-12-11): the sentence "I designed a platform ... at <project>" was not flagged. The project name was used as a workplace. No employer name was in the sentence, so no rule of `flag_project_employer_misattribution` matched.
- Baseline from the six letter-voice runs (780 letters, details in `notes.md`):
  - 9 final letters (1.2%) write a project as a workplace ("at <project>"). The check flags none of them.
  - 73 final letters still have a misattribution finding. Of their 96 findings: 47 name the employer in the same sentence, 40 carry the employer from earlier in the paragraph, 9 come from the target-company rule.
  - The target-company findings read include "applying for the Product Engineer role at Copperline Transit" and "the Platform Engineer position at Bramble Post". These are about the job applied for, not past work.
- The paragraph repair (attempt 2b of `tasks/active/misattribution-rewrite/`) is on `main`. This task does not change the repair method. It changes the detector, the critique line and one line of the repair prompt.
- Branch: `task/misattribution-detect` from `main` (7bc112a or later), in the main checkout. Do not make a clone or a worktree. Do not make a new `.venv` or `node_modules`.
- Use made-up names only in tests and fixtures. Do not use the user's real CV text, names, employers or projects.
- Docstrings with description, arguments and returns on all new functions. Documentation in ASD-STE100 Simplified Technical English, with a mermaid diagram and no emojis.

## Plan

```mermaid
flowchart TD
    S[Letter sentence with a project] --> W{"at / while at / joined / role at + project name?"}
    W -- yes --> F1[New finding: kind project_as_workplace]
    W -- no --> E[Employer rules, as today]
    T[Target company rule] --> R{"Role word before 'at / for' + company?"}
    R -- yes --> K[Skip: about the job applied for]
    R -- no --> F2[Finding, as today]
    F1 --> C[Critique line and repair prompt name the workplace wording]
    C --> P[Existing rewrite and paragraph repair]
```

The steps are in `handoff.md` (D1 to D4).

## Acceptance Criteria
- [ ] Red tests first, made-up names only, and see them fail before the change (cases in `handoff.md`).
- [ ] Grounding suites, both datasets (`python main.py eval grounding` and `python main.py eval grounding --dataset tests/fixtures/eval/grounding_holdout`): report `micro.precision`, `micro.recall`, `clean_false_positive_rate` and `sentence.false_negatives` before and after. Fixed rule: `micro.recall` must not drop and `sentence.false_negatives` must not rise on either dataset; `clean_false_positive_rate` must not rise.
- [ ] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest.
- [ ] Reviewer, rescore (no model calls): score the 780 saved final letters of `~/scratch/voice/a3/out/` with the old and the new detector. Fixed rule: (a) the new detector flags all 9 "at <project>" sentences; (b) target-company findings where a role word comes before "at" or "for" fall to 0; (c) every other old finding is still found.
- [ ] Reviewer, repair replay: run the existing rewrite and paragraph repair (the attempt 3 script path) on the 9 letters of (a), 3 samples each (27 tries), with the branch code. Fixed rule: (1) at least 70% of the tries end with no misattribution finding; (2) no more than 10% of the tries get a new hard-fail issue.
- [ ] The user generates one letter and pastes the "Copy results" output; a project written as a workplace is flagged, or the letter has none.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Status
`ready` (2026-12-11, brief for Cursor or opencode in `handoff.md`)
