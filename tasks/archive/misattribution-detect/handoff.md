# Hand-over: Misattribution Detection Gaps

For the coding agent. Make a new branch, `task/misattribution-detect`, from `main` (commit 7bc112a or later), in the main checkout. Commit your work on that branch. Do not make a clone, a worktree, a new `.venv`, or a new `node_modules`. Read `task.md` and `notes.md` in this folder first.

## Problem

`flag_project_employer_misattribution` (`apps/backend-py/src/generation/cover_letter_grounding.py`, about line 1507) finds a project placed at an employer. It needs an employer name, an intern word, or "at/for <target company>" in the sentence or in the paragraph. Two gaps:

1. Missed case. The letter writes the project as a workplace: "At Finch Classifier, I applied supervised fine-tuning to improve classification precision." No employer is named, so nothing is flagged. 9 of 780 measured letters have this, and the check flags none.
2. False alarm. The target-company rule (about line 1690) flags "at <target>" or "for <target>" as past work. It also flags the job applied for: "I am applying for the Product Engineer role at Copperline Transit, leveraging my recent experience with Campus Queue."

```mermaid
flowchart TD
    S[Sentence that resolves to a project] --> A{"Workplace wording + project name?"}
    A -- yes --> N[Finding: kind project_as_workplace, employer empty]
    A -- no --> O[Employer and intern rules, as today]
    S --> T{"at/for + target company?"}
    T -- no --> Z[No target finding]
    T -- yes --> R{"Role word just before 'at/for'?"}
    R -- yes --> Z
    R -- no --> F[Target finding, as today]
    N --> C[Critique line D3 and repair prompt line D4]
```

## Changes

1. Red tests first. Write the tests below in `apps/backend-py/tests/unit/test_project_employer_attribution.py` (detector) and `tests/unit/test_misattribution_rewrite.py` (critique and repair prompt). Run them and see the new positive cases fail before you change the code.
2. D1, workplace wording. In `flag_project_employer_misattribution`, for each sentence that names a profile project (use `resolve_project_name`, the named match only, not the unnamed-word match), flag the sentence when the project name directly follows one of these, case-insensitive, with an optional "the" between:
   - "at", "while at", "joined", "role at", "position at", "time at", "work at", "worked at", "working at".
   Do not flag when "at" comes after "look", "looks", "looked", or "looking" (for example "looking at Finch Classifier's errors"). Do not flag when the project name is also a profile employer name (use `_employer_variants`), because then the employer rules apply. The `_SEPARATE_WORK_RE` skip in `_add` stays as it is.
   The finding has `sentence`, `project`, `employer: ""`, `kind: "project_as_workplace"` and `reason`: "Project <name> is written as a workplace ("<matched words>"). A personal project is not an employer." All other findings get `kind: "employer"`. The de-duplication by sentence stays.
3. D2, role words. In the target-company rule, skip a match when one of these words comes directly before "at" or "for", with no other word between them: "role", "position", "opening", "opportunity", "vacancy", "job", "manager", "team". Examples that must not be flagged: "the Product Engineer role at Copperline Transit", "this role at Glasswater Clinic", "the Platform Engineer position at Bramble Post", "Dear Hiring Manager at Copperline Transit", "join the team at Copperline Transit". "I built Campus Queue at Copperline Transit" and "I built Campus Queue for Copperline Transit" are still flagged.
4. D3, critique. In `cover_letter_validator.py` (about line 200), a finding with `kind == "project_as_workplace"` gives this critique line: "<project> is the candidate's own project, not a workplace. Do not write "at <project>". Write "in my <project> project" or "on my <project> project"." The other findings keep the current lines.
5. D4, repair prompt. In `misattribution_repair.py` `_build_messages`, add one sentence to the PROJECT instruction: "Do not write a project as a workplace, for example "at <project>"." Use the project names of the paragraph. Do not change the split method, the answer format or the checks.
6. Update the docstring of `flag_project_employer_misattribution` for D1 and D2. Add a CHANGELOG line under Unreleased.
7. The frontend shows `project`, `employer` (when not empty) and `reason` for each finding today (`cover-letter-validation.tsx`, about line 382). An empty `employer` is already handled. If the TypeScript type for a finding needs `kind`, add it as optional. Do not change the panel layout.

## Tests (made-up names only)

Detector (profile: employer "Harbor Finch", projects "Finch Classifier" and "Campus Queue"; target company "Copperline Transit"):

| Sentence | Expected |
|---|---|
| "At Finch Classifier, I applied supervised fine-tuning to improve precision." | flagged, kind `project_as_workplace` |
| "In my role at Campus Queue, a Java application, I added tests for queue rules." | flagged, kind `project_as_workplace` |
| "Similarly, at the Finch Classifier, I used fine-tuning." | flagged |
| "While looking at Finch Classifier errors, I found a labeling bug." | not flagged |
| "In my Finch Classifier project, I applied fine-tuning." | not flagged |
| "Outside my internship, at Finch Classifier I applied fine-tuning." | not flagged (separate-work words) |
| "At Harbor Finch, I added tests for queue rules in Campus Queue." | flagged, kind `employer` (as today) |
| "I am applying for the Product Engineer role at Copperline Transit, using my experience with Campus Queue." | not flagged |
| "Dear Hiring Manager at Copperline Transit, Campus Queue taught me to test queue rules." | not flagged |
| "I built Campus Queue for Copperline Transit." | flagged, target company (as today) |

Also: a profile whose project name equals an employer name gives only the employer finding, not a `project_as_workplace` finding.

Critique and repair prompt:
- a `project_as_workplace` finding gives the D3 critique line, with the project name;
- an employer finding gives the same critique line as today;
- the repair messages for a paragraph with a project contain the D4 sentence with that project name.

## Decision rule (fixed before any code change)

- R1: the new tests fail before the change where this brief says they should, and pass after it. The existing detector tests pass without changes.
- R2: grounding suites, both datasets, before and after: `micro.recall` must not drop and `sentence.false_negatives` must not rise on either dataset; `clean_false_positive_rate` must not rise. Report the four metrics of `task.md`.
- R3: backend black, ruff, mypy gate (0 new errors; never `--update`), full pytest. If a frontend file changes: eslint, tsc, prettier, vitest.
- If a rule fails, report the numbers and stop; do not tune after the run.
- The reviewer runs the rescore and the repair replay of `task.md` after the review. Their rules do not change.

Record the results in `notes.md` and tick the criteria in `task.md` that you completed. Commit only the files that this brief names and the new tests. Never `git add -A`.
