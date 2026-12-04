# Task: The Rewrite Fixes Project-Employer Misattribution

## Goal
When a cover letter places a personal or academic project at an employer, the grounding rewrite must fix the sentence, not only be told about it. Today the check finds the error and the letter is marked reject, but the rewrite usually keeps the error, so the user gets a rejected letter instead of a correct one.

## Context (2026-12-04)
- `flag_project_employer_misattribution` (`apps/backend-py/src/generation/cover_letter_grounding.py`, about line 1499) returns findings `{"sentence": str, "reason": str}`. The project name and the employer name are only inside the `reason` text (`_add`, about line 1636).
- `build_grounding_rewrite_critique` (`cover_letter_validator.py`) adds one generic line per finding: "Describe this project as separate work: personal or academic work that is not done at, during, or for the employer's job." It does not name the project or the employer.
- `cover_letter_service.py` (about line 415) runs one full rewrite when a hard-fail issue is present, validates again, and stops. The rewrite prompt is in `CoverLetterWriter.rewrite` (`cover_letter_writer.py`, about line 648; temperature 0.8).
- Measured on 2026-12-04 (`tasks/active/letter-overclaim/handoff.md`, Review): in 4 of 5 letters that had a misattribution in the first draft, the error was still there after the rewrite. A live letter on 2026-12-04 had the same result: a solo hackathon project was placed at the candidate's former employer, and the rewrite kept it.
- A checked single-sentence rewrite already exists for stock phrases (`stock_phrase_polish.py`, `polish_stock_phrases`): it rewrites only the flagged sentences, checks each new sentence, and keeps the old sentence when the check fails. Use it as the pattern.

```mermaid
flowchart TD
    D[First draft] --> V[Validator]
    V --> M{Misattribution?}
    M -- no --> K[Letter kept]
    M -- yes --> R[Full rewrite with a critique that names project and employer]
    R --> V2[Validator]
    V2 --> M2{Misattribution still there?}
    M2 -- no --> K
    M2 -- yes --> S[Sentence repair: rewrite only the flagged sentences]
    S --> V3[Validator]
    V3 --> X{Still there?}
    X -- no --> K
    X -- yes --> J[Reject, as today]
```

## Plan (fixed before code)
| Part | Change |
|---|---|
| A1 | Findings carry structured fields: add `"project"` and `"employer"` to each finding of `flag_project_employer_misattribution`. Keep `"sentence"` and `"reason"` as they are. |
| A2 | The critique names both: for each finding, a line such as "<project> is the candidate's own project. It was not done at, during, or for <employer>. Write about <project> in its own sentence that names no employer, or remove it." |
| A3 | Sentence repair: a new function (for example `repair_misattributed_sentences` in a new module next to `stock_phrase_polish.py`) rewrites only the flagged sentences after a failed full rewrite. One LLM call for all flagged sentences, low temperature, structured output (the pattern of the other JSON tasks). Each new sentence is checked again with `flag_project_employer_misattribution` and with the hard-fail checks on the whole letter; a new sentence that fails is not used, and the old sentence stays. |
| A4 | `cover_letter_service.py`: after the full rewrite, if `PROJECT_EMPLOYER_MISATTRIBUTION` is still present, run the sentence repair once, then validate again. Record `details["misattribution_repair"]` (`applied`, `sentences`, `fixed`, `ms`). No other change to the flow. The pipeline stage keeps its rule (a remaining hard-fail issue means `needs_review`). |
| A5 | `CHANGELOG.md`: one line under Unreleased. |

Out of scope: the misattribution check itself (no change to what it flags), the overclaim check, the writer prompt rules, the demo seed.

## Acceptance Criteria
- [x] Red tests first, with made-up names only (Acme Securities, Project Atlas, Project Beacon): findings have `project` and `employer`; the critique names both; the sentence repair replaces only flagged sentences; a repaired sentence that still misattributes is not used; the service runs the repair only when the misattribution survives the full rewrite (stub router, no Ollama).
- [x] Grounding suites give the same numbers before and after (`python main.py eval grounding`, and the same with `--dataset tests/fixtures/eval/grounding_holdout`, from `apps/backend-py`).
- [x] Measure set: first drafts from the writer suite (`qwen2.5:7b`, `--samples 2`, about 130 letters). Keep each draft with a misattribution. If there are fewer than 10, run more samples until there are at least 10, and say how many.
- [x] On the same drafts, measure the old path (current full rewrite) and the new path (A2 critique, then A3 repair when needed). Report for each path: misattributions fixed, still present, and letters with a new hard-fail issue. A new hard-fail issue is one that is in the after set and not in the before set of the same letter; check that the before set is computed with `HARD_FAIL_ISSUES` itself (the letter-overclaim measure had a defect here).
- [ ] Rule fixed before the run: the new path fixes at least 70% of the misattributed drafts, and new hard-fail issues are in no more than 10% of them. If the rule fails, report the numbers and stop; do not tune after the run. Result: failed. The new path fixed 31 of 68 (45.6%); new hard-fail issues 3 of 68 (4.4%).
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest.
- [ ] The user generates one letter for a job after apply and checks the proofread panel.

## Status
`ready`
