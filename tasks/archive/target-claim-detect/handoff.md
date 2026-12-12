# Hand-over: Target-Company Rule Flags Only Claims of Past Work

For the coding agent. Make a new branch, `task/target-claim-detect`, from `main` (commit 0163fe7 or later), in the main checkout. Commit your work on that branch. Do not make a clone, a worktree, a new `.venv`, or a new `node_modules`. Read `task.md` and `notes.md` in this folder first.

## Problem

`flag_project_employer_misattribution` (`apps/backend-py/src/generation/cover_letter_grounding.py`, target-company rule about line 1780) flags a sentence that names a profile project and contains "at <target>" or "for <target>". It skips only a role word directly before "at" or "for" (`_TARGET_ROLE_BEFORE_AT_FOR`). In 780 measured letters it fires on 44 sentences, and none of them is a claim of past work at the target company (see `notes.md`). Most link the project to the company's needs: "directly relevant to the work you will be doing at Quartz Orchard Systems".

```mermaid
flowchart TD
    S[Sentence names a profile project] --> M{"at/for + target company, no role word before it?"}
    M -- no --> Z[No target finding]
    M -- yes --> K[Clause of the match: text from the last clause break up to 'at/for']
    K --> Q{"Cue word in the clause? will, would, need, relevant, like, ..."}
    Q -- yes --> Z
    Q -- no --> P{"Past work: 'I' + past verb in the clause, or a workplace opener + 'I' + past verb"}
    P -- no --> Z
    P -- yes --> F[Target finding, as today]
```

## Changes

1. Red tests first. Add the tests below to `apps/backend-py/tests/unit/test_project_employer_attribution.py`. Run them and see the new negative cases fail before you change the code.
2. D1, past-work clause. In the target-company rule, after a match and the role-word skip, keep the finding only when the clause of the match states past work:
   - Clause: the text from the last clause break before "at/for <target>" up to "at/for". Clause breaks: ",", ";", ":", and the words "which", "that", "where", "who".
   - Skip when the clause contains a cue word (whole words, any case): "will", "would", "could", "can", "need", "needs", "needed", "require", "requires", "required", "valuable", "relevant", "crucial", "critical", "key", "essential", "align", "aligns", "mirror", "mirrors", "mirroring", "like", "similar", "analogous", "help", "contribute", "bring", "continue", "your".
   - Past work is one of these:
     - the clause has "I" (or "we") followed later in the clause by a past-tense verb: a word that ends in "ed", or one of "built", "made", "wrote", "led", "ran", "did", "took", "drove", "set", "kept", "put", "brought", "began", "grew", "won", "taught", "found", "held";
     - the sentence starts with a workplace opener before the target, "At", "While at", "During my time at", followed by "<target>," and then "I" plus a past-tense verb.
   - Use named constants and small helper functions with docstrings and type hints. Keep the role-word skip.
3. D2, documentation. Update the docstring of `flag_project_employer_misattribution` for D1. Add a CHANGELOG line under Unreleased.
4. Do not change any other rule, the critique, the repair, or the frontend.

## Tests (made-up names only)

Profile: employer "Harbor Finch", projects "Finch Classifier" and "Campus Queue". Target company "Copperline Transit". You can reuse `_finch_classifier_profile()` and `_copperline_job()` in the test file.

| Sentence | Expected |
|---|---|
| "My work on Campus Queue is directly relevant to the work you will be doing at Copperline Transit." | no finding |
| "I added tests in Campus Queue, which would help ensure reliable results at Copperline Transit." | no finding |
| "Campus Queue gave me skills that are valuable at Copperline Transit." | no finding |
| "I wrote Campus Queue with Python, much like the systems used at Copperline Transit." | no finding |
| "Campus Queue shows my care for data quality, a key need for Copperline Transit." | no finding |
| "I am eager to continue building queue tools like Campus Queue at Copperline Transit." | no finding |
| "Campus Queue positions me well for the role of Platform Engineer at Copperline Transit." | no finding |
| "I built Campus Queue for Copperline Transit." | target finding (existing test) |
| "I developed a queue tool at Copperline Transit through Campus Queue." | target finding |
| "At Copperline Transit, I built Campus Queue." | target finding |
| "While at Copperline Transit, I extended Campus Queue." | target finding |
| "During my time at Copperline Transit, I tested Campus Queue." | target finding |

Do not use "internship" or "role at" in these target cases: the intern rule and the role-word skip already decide those sentences.

The existing target tests must pass without change, including `test_target_company_project_sentence_is_flagged`, `test_project_linked_to_target_needs_is_not_flagged`, `test_profile_employer_target_rule_does_not_double_count`, `test_target_role_application_lines_are_not_flagged` and `test_target_for_company_past_work_is_still_flagged`.

## Checks before the report

Commands, from `apps/backend-py`, one at a time.

Format check:

```bash
.venv/bin/python -m black --check main.py scripts/ src/ tests/
```

Lint check:

```bash
.venv/bin/python -m ruff check main.py scripts/ src/ tests/
```

Type gate (never add `--update`):

```bash
.venv/bin/python scripts/mypy_gate.py
```

Full tests:

```bash
.venv/bin/python -m pytest -q
```

Grounding suite, default dataset, on `main` and on the branch:

```bash
.venv/bin/python main.py eval grounding
```

Grounding suite, holdout dataset, on `main` and on the branch:

```bash
.venv/bin/python main.py eval grounding --dataset tests/fixtures/eval/grounding_holdout
```

## Decision rules (fixed before the change)

- R1. Red tests first: the new negative cases fail before the change.
- R2. Grounding suites, both datasets: `micro.recall` does not drop, `sentence.false_negatives` does not rise, `clean_false_positive_rate` does not rise.
- R3. Backend checks pass, mypy gate 0 new errors.
- R4 (reviewer, after the report). Rescore of the 780 saved letters: at most 2 of the 44 listed sentences still give a target finding; every other finding is unchanged; no new target finding.
- If a rule fails, report the numbers and stop. Do not tune the cue words or the verb list after a run.

## Report

Write a review section in `notes.md` with: the changed files, the red and green test counts, the grounding numbers on `main` and on the branch, and the check results. Tick the criteria that you did in `task.md`. Do not merge into `main` and do not push.
