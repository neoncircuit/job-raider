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
- [x] The user generates one letter for a job after apply and checks the proofread panel. (2026-12-11: no misattribution finding; see notes.md, Closure.)

## Attempt 2 (2026-12-07)

### Diagnosis (fixed before the plan)
- Run: 130 first drafts (`qwen2.5:7b`, 2 samples, grounding fixture). 75 drafts (58%) had a misattribution. The current path (named critique, full rewrite, sentence repair) fixed 38 of 75 (50.7%).
- Fixture review: 11 sampled flags were read with their paragraph. All 11 are real misattributions (for example "At Northstar Ledger, I developed a FastAPI service called Ledger Bridge", and the next sentences of that paragraph about the same project). The fixture does not need a change.
- Findings by rule (112 findings): paragraph carry 53, employer in the same sentence 38, target company 18, intern word 3.
- Findings that stay after the current path (54): paragraph carry 34, same sentence 14, intern word 3, target company 3.
- The sentence repair ran on 42 letters and 59 sentences. It kept 8 replacements.
- Root cause: the detector checks the paragraph. An employer named in one sentence applies to every later project sentence in the same blank-line paragraph. But every instruction says "sentence":
  - writer rule 20 (and rule 19 of the classic rules): "Describe internship work and project work in separate sentences";
  - the critique: "Write about <project> in its own sentence that names no employer";
  - the repair prompt: "Do not name the employer in the rewritten sentence".
  A carried sentence ("This project involved ...") names no employer, so a sentence-level fix cannot clear it.

```mermaid
flowchart TD
    D[First draft, writer rule: own paragraph] --> V[Validator]
    V --> M{Misattribution?}
    M -- no --> K[Letter kept]
    M -- yes --> R[Full rewrite, critique: own paragraph]
    R --> V2[Validator]
    V2 --> M2{Still there?}
    M2 -- no --> K
    M2 -- yes --> P[Paragraph repair: split each flagged paragraph into an employer paragraph and a project paragraph]
    P --> C{Detector and hard-fail checks pass?}
    C -- yes --> K
    C -- no --> O[Keep the old paragraph, reject as today]
```

### Plan (fixed before code)
| Part | Change |
|---|---|
| B1 | Writer rules (`cover_letter_writer.py`, rule 20 and classic rule 19): replace "Describe internship work and project work in separate sentences" with "Describe each project in its own paragraph. That paragraph names no employer, job, or internship, and it does not continue a paragraph about a job". |
| B2 | Critique line (`build_grounding_rewrite_critique`): "<project> is the candidate's own project. It was not done at, during, or for <employer>. Move <project> to its own paragraph that names no employer, job, or internship, or remove it." |
| B3 | Repair at paragraph level (`misattribution_repair.py`): group findings by blank-line paragraph. One LLM call for each flagged paragraph (temperature 0.2). The model returns two blocks, `WORK:` (the paragraph without any project) and `PROJECT:` (the project text as the candidate's own work, with no employer, job, or internship word). The letter gets the two blocks as two paragraphs in place of the old one. Keep the change only when the detector finds no misattribution in the two new paragraphs and the whole letter has no new hard-fail issue. Otherwise keep the old paragraph. Keep the public function name and the result fields (`sentences` becomes the count of flagged sentences in the paragraphs; add `paragraphs`). |
| B4 | `cover_letter_service.py`: no flow change. `details["misattribution_repair"]` gets `paragraphs`. |
| B5 | CHANGELOG line under Unreleased. |

Out of scope: the detector itself (no change to what it flags), the overclaim check, the demo seed.

### Acceptance Criteria (Attempt 2)
- [x] Red tests first, made-up names only: the writer rules and the critique say "paragraph"; the repair splits one flagged paragraph into a work paragraph and a project paragraph; a carried sentence ("This project ...") is fixed by the split; a project block that still names the employer is not used and the old paragraph stays; a reply in the wrong format leaves the letter unchanged; a split that adds a hard-fail issue is not used. Result: 4 of 11 tests failed before the code (2026-12-07).
- [x] Grounding suites (both datasets) give the same numbers before and after (the detector does not change). Result: equal (all 36 metrics, both datasets).
- [x] Measure with a new scratch script, one run for each arm on the same 65 pairs, 2 samples (130 drafts): arm A is `main` (current rules and sentence repair), arm B is this branch. Report for each arm: drafts with a misattribution, misattributed drafts fixed by the end of the path, letters with a new hard-fail issue (computed with `HARD_FAIL_ISSUES` itself), and final letters with any misattribution out of 130. Result: arm A 73 misattributed, 39 fixed, 3 with a new hard-fail issue, 34 final letters misattributed; arm B 71 misattributed, 60 fixed, 3 with a new hard-fail issue, 11 final letters misattributed.
- [ ] Rule fixed before the run, for arm B: (1) at least 70% of the misattributed drafts are fixed by the end of the path; (2) new hard-fail issues in no more than 10% of them; (3) drafts with any other hard-fail issue (not misattribution) are no more than arm A plus 5 percentage points, so the writer rule does not make drafts worse. If a rule fails, report the numbers and stop; do not tune after the run. Result: failed. (1) passed: 60 of 71 fixed (84.5%). (2) passed: 3 of 71 (4.2%). (3) failed: drafts with another hard-fail issue 50 of 130 (38.5%) against arm A 40 of 130 (30.8%); the limit was 35.8%.
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest. Result: black, ruff, mypy gate (177 known, 0 new), pytest 2804 passed.
- [x] The user generates one letter for a job after apply and checks the proofread panel. (2026-12-11: no misattribution finding; see notes.md, Closure.)

### Attempt 2b (2026-12-07, the user chose to drop B1)
- Change: B1 is removed. The writer rules go back to the `main` text ("Describe internship work and project work in separate sentences"). B2, B3, B4 and B5 stay.
- Reason: B1 is the only part that changes the first draft, and it did not reduce misattributed drafts (73 on `main`, 71 with B1).
- Measure: one new run (arm C) on this branch with the same script, the same 65 pairs and 2 samples. Arm A from 2026-12-07 is the baseline; it is not run again.

- [x] Rule fixed before the run, for arm C: (1) at least 70% of the misattributed drafts are fixed by the end of the path; (2) new hard-fail issues in no more than 10% of them; (3) drafts with any other hard-fail issue are no more than 35.8% (arm A 30.8% plus 5 percentage points). If a rule fails, report the numbers and stop; do not tune after the run. Result: passed. (1) 55 of 68 fixed (80.9%). (2) 3 of 68 (4.4%). (3) 37 of 130 (28.5%). Final letters misattributed: 13 of 130 (arm A: 34).
- [x] Backend checks pass again after the B1 revert: black, ruff, mypy gate (0 new errors; never `--update`), full pytest. Result: black, ruff, mypy gate (177 known, 0 new), pytest 2803 passed.

## Status
`done` (2026-12-11, closed by the user. Attempt 1 failed its 70% rule and was merged as a partial improvement. Attempt 2b passed its fixed rule and is on main (cda8298, 83a5ac7). The live failure of 2026-12-05 was a project written as a workplace; `tasks/archive/misattribution-detect/` now flags that wording. The live letter of 2026-12-11 had no misattribution; see notes.md, Closure.)
