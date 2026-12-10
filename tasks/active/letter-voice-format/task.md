# Task: Letter Voice and Format

## Goal
Every cover letter speaks in the first person ("I", "my") and has no section labels or markdown. Today some letters speak about the candidate by name ("Alex Example has built ..."), and some letters copy the prompt structure as labels ("**Concrete Hook:**").

## Constraints & Context
- Branch: `task/letter-voice-format` in the main checkout. Do not make a clone or a worktree. Do not make a new `.venv` or `node_modules`.
- Live letters (2026-12-07), described without the user's data:
  - Letter 1 spoke about the candidate in the third person in every paragraph and ended "I encourage you to consider <name>'s application". It had no greeting.
  - Letter 2 (same job, generated again) started with the line "**Concrete Hook:**", and had "**Experience Paragraph 1:**" to "**Call to Action:**" as paragraph labels.
- Measured in saved drafts from the 2026-12-07 misattribution runs (made-up fixture profiles, `qwen2.5:7b`, 130 drafts for each run):
  - drafts that name the candidate in the body (third person): 20 of 130 and 23 of 130 (15% to 18%);
  - drafts with `**` markdown: 5 and 3; drafts with a label line: 0 and 0.
- Code facts:
  - The writer rules (`_COVER_LETTER_RULES` and `_CLASSIC_COVER_LETTER_RULES` in `cover_letter_writer.py`) call the writer's subject "the candidate" and do not say "first person". Modern rule 17 lists the structure as "(1) concrete resume hook ... (2-3) evidence paragraph ... (final) brief CTA". No rule forbids labels or markdown.
  - The rewrite uses the same system rules (`_system_prompt_for_style`).
  - The writer already runs one deterministic cleanup on its output: `remove_em_dashes` (`stock_phrase_polish.py`), at three call sites in `cover_letter_writer.py`.
  - The validator has no check for voice or labels. `HARD_FAIL_ISSUES` (`cover_letter_validator.py`) decides when the grounding rewrite runs.
- Use made-up names only in tests and fixtures. Do not use the user's real CV text, names, employers or projects.
- Docstrings with description, arguments and returns on all new functions. Documentation in ASD-STE100 Simplified Technical English, no emojis.

## Plan

```mermaid
flowchart TD
    W[Writer or rewrite output] --> L[remove_section_labels: drop label lines and markdown]
    L --> E[remove_em_dashes, as today]
    E --> V[Validator]
    V --> T{Candidate named in the body?}
    T -- yes --> H[THIRD_PERSON_VOICE: hard fail]
    H --> R[Grounding rewrite with a first-person critique line]
    T -- no --> K[Other checks, as today]
```

| Step | Change |
|---|---|
| C1 | Writer rules (both rule sets): add a rule: "Write in the first person as the candidate: use I, me, and my. Never write about the candidate by name or as he, she, or they. Do not write section labels, headings, markdown such as ** or #, or bullet points. Do not label the paragraphs." |
| C2 | New function `remove_section_labels(text)` (next to `remove_em_dashes`): remove each line that is only a label (a bold label such as `**Concrete Hook:**`, a markdown heading such as `# Hook`, or a line of at most 5 words that ends with a colon), then remove `**` and `__` markers that are left. Keep the greeting ("Dear Hiring Manager,") and the sign-off. Run it at the three call sites before `remove_em_dashes`. |
| C3 | New issue `THIRD_PERSON_VOICE` in the validator, in `HARD_FAIL_ISSUES`. The letter body (the text before the sign-off line, such as "Sincerely," or "Best regards,") contains the candidate's first name or full name, or the words "the candidate". "My name is <name>" does not count. Details: `third_person_sentences` (the sentences that matched). |
| C4 | Critique line in `build_grounding_rewrite_critique` for `THIRD_PERSON_VOICE`: "Write the whole letter in the first person (I, me, my). Do not write about <first name> by name or as he, she, or they." |
| C5 | The proofread panel shows the new issue with a readable label (`proofread-labels.ts`), and the copied report includes it. |
| C6 | CHANGELOG line under Unreleased. |

Out of scope: the misattribution check and repair, the stock-phrase polish, the letter structure rules other than the labels.

## Acceptance Criteria
- [x] Red tests first, made-up names only (result: the backend file failed at collection, the new frontend test failed, 2026-12-07):
  - `remove_section_labels` removes "**Concrete Hook:**", "**Experience Paragraph 1:**", "# Hook" and "Call to Action:" lines, and removes `**` around words in a sentence;
  - it keeps "Dear Hiring Manager,", "Sincerely,", the name line, and a sentence that contains a colon ("I used three tools: Python, Docker and FastAPI.");
  - the validator gives `THIRD_PERSON_VOICE` for "Alex Example has built three services." and for "The candidate built three services.";
  - the validator does not give it for "My name is Alex Example." or for the name in the sign-off;
  - `THIRD_PERSON_VOICE` is in `HARD_FAIL_ISSUES`, and the critique has the first-person line;
  - both writer rule sets contain the first-person and no-labels rule.
- [x] Run the new tests and see them fail before the change.
- [x] Grounding suites (both datasets): report the numbers before and after. Fixed rule: `micro.recall` must not drop, and `clean_false_positive_rate` must not rise on either dataset. Result: equal, all metrics, both datasets.
- [x] Measure with a scratch script, one run for each arm on the 65 grounding pairs, 2 samples (130 drafts): arm A is `main`, arm B is this branch. The script follows the service path: a grounding rewrite when the draft has any hard-fail issue, then the misattribution repair when the misattribution is still there. Report for each arm: drafts in the third person, final letters in the third person, final letters with a label line or `**`, drafts with any other hard-fail issue (not `THIRD_PERSON_VOICE`), and final letters with any hard-fail issue. Result: see notes.md, Results.
- [ ] Rule fixed before the run, for arm B: (1) final letters in the third person: no more than 4 of 130; (2) final letters with a label line or `**`: 0; (3) drafts with any other hard-fail issue: no more than arm A plus 5 percentage points; (4) final letters with any hard-fail issue: no more than arm A. If a rule fails, report the numbers and stop; do not tune after the run. Result: failed. (1) passed: 3 of 130. (2) passed: 0. (3) passed: 93 of 130 in both arms. (4) failed: 22 final letters against 15 for arm A.
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest. Frontend checks pass for C5: lint, type check, unit tests. Result: black, ruff, mypy gate (177 known, 0 new), pytest 2817 passed; frontend lint (0 errors, 1 old warning in public/mockServiceWorker.js), format, type check, 464 unit tests passed.
- [x] Attempt 2 (2026-12-07, after rule 4 failed): fix the two false alarms in the voice check, test-first: Result: done in fcede29; 20 voice tests pass.
  - a letter with no sign-off line that ends with a name line and contact lines ("Alex Example", then "alex@example.com" or "Email: alex@example.com") does not give `THIRD_PERSON_VOICE`;
  - "I am Alex Example with a background in data." and "I'm Alex Example." do not give it;
  - "Alex looks forward to the interview." before such a closing still gives it.
- [x] Attempt 2 measure, report only: score the saved arm B final letters again with the fixed check. Result: 22 to 18 final letters with a hard-fail issue; 1 voice flag is left (the real third-person letter).
- [ ] Attempt 2 rule, fixed before the run: run arm B again (same script, 130 drafts). The same four rules apply against the arm A numbers above: (1) final letters in the third person: no more than 4; (2) final letters with a label line or `**`: 0; (3) drafts with any other hard-fail issue: no more than 76.5% (99 of 130); (4) final letters with any hard-fail issue: no more than 15. If a rule fails, report the numbers and stop; do not tune after the run. Result: failed. (1) failed: 5. (2) passed: 0. (3) passed: 76 of 130. (4) failed: 19.
- [x] Attempt 3 (2026-12-09, the user chose "measure again"): repeat measure, no code change. Result (2026-12-10): all four rules passed. (1) arm B mean 3.3 (1 to 5). (2) 0 in each arm B run. (3) arm B mean 87.7, limit 94.7. (4) arm B mean 20.3, arm A mean 27.3. Details are in `notes.md`. Rules fixed before the run:
  - Arms: arm A is `main` (d0755d6); arm B is this branch (ab9393e). Each arm runs from a `git archive` copy in scratch, with the main `.venv`. Since the branch base (d8ee9e5), `main` changed only the company-site finder and a two-line page-parse fix; neither is on the letter path.
  - Runs: 3 runs per arm, 130 drafts each (390 per arm), in the order A, B, A, B, A, B. Same script as attempt 2 (write, grounding rewrite, misattribution repair).
  - Scratch third-person rule, fixed now: as before, but email addresses are removed first, and the closing block (a name line, contact lines with an email, phone, or link) at the end of the body is ignored. The self-check covers these cases.
  - Rule 4 scoring: the final letters of both arms are scored with the arm B validator, so third-person voice counts in both arms.
  - (1) Final letters in the third person: arm B mean no more than 4 per run.
  - (2) Final letters with a label line or `**`: 0 in each arm B run.
  - (3) Drafts with any other hard-fail issue (voice not counted): arm B mean no more than arm A mean + 5.
  - (4) Final letters with any hard-fail issue (arm B validator): arm B mean no more than arm A mean.
  - Report the mean and the lowest and highest run for each measure. If a rule fails, report the numbers and stop; do not tune after the run.
- [x] The user generates one letter and pastes the "Copy results" output; the letter is in the first person and has no labels. Result (2026-12-11): passed. Details are in `notes.md`.

## Status
`in review` (2026-12-11, attempt 3 passed all four rules and the user check passed; next: review and merge)
