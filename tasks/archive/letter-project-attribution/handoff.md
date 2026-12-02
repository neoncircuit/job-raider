# Handoff: letter-project-attribution

## Brief for opencode: Projects placed at an employer (2026-12-02)

**State:** `main` is at 30af4c8. Read `task.md` in this folder first. Backend only.

```mermaid
flowchart TD
    S[letter sentence] --> P{names a profile project?}
    P -- no --> OK[no flag]
    P -- yes --> E{names a profile employer, or internship or intern?}
    E -- no --> OK
    E -- yes --> T{project text names that employer?}
    T -- yes --> OK
    T -- no --> F[flag: project placed at employer]
    F --> I[CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION]
    I --> C[build_grounding_rewrite_critique: tell the rewrite to keep the project separate]
```

### Scope
1. **Profile context** (`apps/backend-py/src/generation/cover_letter_writer.py`, `_prepare_profile_context`, line 864): change the heading `Projects:` to `Projects (personal or academic work, not done at any job above):`. Keep the rest of the format.
2. **Prompt rule.** Add one rule to both `_COVER_LETTER_RULES` (line 37) and `_CLASSIC_COVER_LETTER_RULES` (line 104): "Projects are personal or academic work. Never say that a project was built, done, or used at, during, or for a job or internship listed under Work Experience, unless that project's own description names that employer. Describe internship work and project work in separate sentences." Keep the numbering correct. Check whether the rewrite path uses its own rule text; if so, add the rule there too.
3. **Check** in `apps/backend-py/src/generation/cover_letter_grounding.py`, for example `flag_project_employer_misattribution(letter_text, profile) -> list[dict]`:
   - Split sentences with `split_letter_sentences`. Find a project with `resolve_project_name` (line 1406) using the profile project names.
   - Employer terms: each `profile.experience[].company` (match as whole words, case-insensitive; you may reuse `_normalize_proper_name` or `_same_proper_name`), plus the words "internship" and "intern" when the profile has any experience.
   - Flag the sentence when it names a project and an employer term, and the project's own text (name, description, highlights) does not name that employer.
   - Return items in the same shape as the other flag functions (sentence plus a short reason).
4. **Wiring** in `apps/backend-py/src/generation/cover_letter_validator.py`:
   - Add `CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION` (line 46) and add it to the grounding issue group (see `INFLATED_DURATION` at line 84).
   - Call the check next to the other grounding flags (line 338 to 375), append the issue when it flags, and keep the flagged sentences in `details` like the other checks.
   - `build_grounding_rewrite_critique` (line 131): add a line that names the flagged sentences and says to describe the project as separate work, not as part of the employer's job.
   - If the grounding score (`cover_letter_grounding.py`, penalties near line 3148) counts each grounding issue, add a penalty for the new one with the same size as a similar issue, and say which in the report.

### Must not
- No change to other checks, the selector, scoring, or the CV writer.
- No real CV text or saved letters in tests, fixtures, logs, or the report. Never read any `data/` folder.
- No new LLM call. The fix uses the existing grounding rewrite.

### Tests (red first)
- "During my internship at Acme Labs, I built Project Atlas." is flagged (project text does not name Acme Labs).
- "As an intern, I developed Project Atlas." is flagged.
- "At Acme Labs I tested APIs. Separately, I built Project Atlas." is not flagged (separate sentences).
- A project whose description names "Acme Labs" is not flagged in a sentence that names both.
- A profile with no work experience: "I built Project Atlas to help interns find housing." is not flagged. The words "internship" and "intern" count as employer terms only when the profile has work experience, and only as whole words.
- Validator: a letter with the error gets `PROJECT_EMPLOYER_MISATTRIBUTION`; the critique text names the sentence.
- Prompt: both rule sets contain the attribution rule; the profile context heading labels projects as personal or academic.

### Workflow
- Scratch clone from `main` at 30af4c8, with its own `.venv`. Do not build on the `main` working tree (the app runs there).
- Red tests first, `--maxfail=100`. Record how many new tests failed before the code.
- Backend: black, ruff, mypy gate (`apps/backend-py/scripts/mypy_gate.py`, 0 new errors; never run it with `--update`), full pytest.
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Projects placed at an employer" below this brief, with the apply set.

## Agent report: Projects placed at an employer

### Red test result

- Red run: `apps/backend-py/tests/unit/test_project_employer_attribution.py`
- Result before implementation: one collection error. `flag_project_employer_misattribution` did not exist.
- Nine test bodies were written before implementation. After implementation, all nine passed.

### Apply set

- `apps/backend-py/src/generation/cover_letter_writer.py`
- `apps/backend-py/src/generation/cover_letter_grounding.py`
- `apps/backend-py/src/generation/cover_letter_validator.py`
- `apps/backend-py/tests/unit/test_project_employer_attribution.py`
- `tasks/active/letter-project-attribution/handoff.md` (this report)

### Backend checks

- Black: 421 files left unchanged.
- Ruff: all files passed after one import-block fix.
- Mypy gate: 177 known errors, 0 new errors. `--update` was not used.
- Full pytest: 2745 passed, 1 warning, exit 0.

### Result

- Personal or academic project context is labelled separately from work experience.
- Modern and classic prompts contain the project-employer attribution rule.
- The grounding check flags profile projects placed at a profile employer or internship term.
- The new issue is `CoverLetterIssue.PROJECT_EMPLOYER_MISATTRIBUTION`.
- The rewrite critique names flagged sentences and asks for separate work.
- The grounding penalty includes 10 points for each project-employer misattribution finding.

```mermaid
flowchart TD
    S[letter sentence] --> P{names a profile project?}
    P -- no --> OK[no flag]
    P -- yes --> E{names a profile employer, or intern term?}
    E -- no --> OK
    E -- yes --> T{project text names that employer?}
    T -- yes --> OK
    T -- no --> F[flag project-employer misattribution]
    F --> I[PROJECT_EMPLOYER_MISATTRIBUTION]
    I --> C[grounding rewrite critique]
```

No commit, push, or main working tree change was made.

## Review: Projects placed at an employer (2026-12-02)

**Result:** Ready to apply after one fix. The reviewer made the fix on the clone. The prompt label, the rule in both rule sets (the rewrite uses the same system prompt), the check, the new issue, the critique line, and the 10-point grounding penalty are correct. Tests use only made-up profiles and letters.

### Fix
1. **Sentences that mark the project as separate were flagged.** A probe with made-up sentences showed that "Outside my internship, I built Project Atlas.", "Beyond my internship at Acme Labs, I also built Project Atlas." and "In addition to my internship, ..." were flagged. Each false flag adds a grounding penalty and starts a rewrite that is not needed. Fix: a sentence with a separation word (outside, beyond, besides, apart from, aside from, in addition to, separately, on my own, in my own time) is not flagged (`_SEPARATE_WORK_RE`).

```mermaid
flowchart LR
    S[sentence names a project and an employer term] --> W{separation word?}
    W -- yes --> OK[no flag]
    W -- no --> T{project text names the employer?}
    T -- yes --> OK
    T -- no --> F[flag]
```

Tests: 1 new test with 4 sentences. It failed before the fix. After the fix, all 10 attribution tests pass. Full backend checks on the clone: black, ruff, mypy gate (0 new), pytest 2746 passed.

### Notes
- "My Acme Labs internship and Project Atlas both used Python." is still flagged. The sentence does not place the project at the employer, but the rewrite only splits it, so this is accepted.
- `resolve_project_name` (existing) matches a project name as a substring. A short project name could match inside a longer word. This is not new and is not changed here.

**Apply set:** `apps/backend-py/src/generation/cover_letter_grounding.py`, `apps/backend-py/src/generation/cover_letter_validator.py`, `apps/backend-py/src/generation/cover_letter_writer.py`, `apps/backend-py/tests/unit/test_project_employer_attribution.py` (new), `tasks/active/letter-project-attribution/handoff.md`.

## Live check 1 (2026-12-02, user)

The user generated one letter after the apply (a full stack role at a government technology agency). The letter still placed projects wrongly in two ways, and the new check did not flag them. The user's letter text and names are not copied here; the patterns below use made-up names.

1. **Paragraph scope.** A paragraph opens with the internship ("My role as an Analyst Programmer at Acme Securities involved ..."). The next sentence names a personal project ("Using Python, I built a policy engine for Project Beacon."). The check only looks inside one sentence, so it does not flag this.
2. **The target company.** "I have developed an offline search system at Target Corp through Project Atlas." Target Corp is the company the letter is for. The check only knows the profile employers, so it does not flag this. This claims past work at the hiring company.
3. **Bracketed employer names.** The profile stores the employer as "Acme Securities (AcmeCapital)". `_normalize_proper_name` makes "acme securities acmecapital", which does not match "Acme Securities" in a letter. So even a same-sentence error is missed for such names.

The user also saw an em dash in the letter ("... reliability of AI systems—a key aspect of your team's mission."). The user reads the em dash as a sign of AI-written text. The writer prompts and the rewrite critique contain em dashes themselves, and `_fallback_why_interest` (`cover_letter_writer.py` line 614) puts one into letter text.

## Brief for opencode: Attribution gaps and em dashes (2026-12-02)

**State:** `main` is at fb008af. Read `task.md`, the first brief, the review above, and "Live check 1". Backend only.

```mermaid
flowchart TD
    L[letter] --> E[employer terms: main name and bracketed alias]
    L --> P[paragraphs]
    P --> A{paragraph has a sentence about a profile job?}
    A -- yes --> B{later sentence in that paragraph names a project, not marked separate, project text does not name the employer?}
    B -- yes --> F[flag]
    L --> T{project sentence places the project at the target company?}
    T -- yes --> F
    F --> R[existing grounding rewrite]
    L --> D[final text: em dashes removed in code]
```

### Scope
1. **Employer name variants** (`cover_letter_grounding.py`, `flag_project_employer_misattribution`): build the employer terms from each `company` as the full name, the name without the bracket part, and the text inside the brackets. "Acme Securities (AcmeCapital)" gives "Acme Securities" and "AcmeCapital". Match each as whole words after `_normalize_proper_name`. Skip a variant shorter than 3 characters.
2. **Paragraph scope:** split the letter into paragraphs (blank lines). In a paragraph where a sentence names a profile employer (any variant) or uses "internship" or "intern" (whole word, only when the profile has experience), flag each later sentence of the same paragraph that names a profile project, when:
   - that sentence does not match `_SEPARATE_WORK_RE`, and does not start a new topic with "Separately" or similar (already in the regex); and
   - the project text does not name that employer.
   Keep the same-sentence rule. Dedupe findings by sentence. The reason text names the employer and the project.
3. **Target company:** add the job to the check (`flag_project_employer_misattribution(letter_text, profile, job=None)`; the validator already has `job`). When a sentence names a profile project and names the job's company (whole words, with the same name variants) after "at", "for", "with" or "in", and no profile employer is that company, flag it. Sentences about the company without a project ("contribute to Target Corp's mission") are not flagged.
4. **Em dashes, in code:** add a helper, for example `remove_em_dashes(text) -> str` in `stock_phrase_polish.py`:
   - "word—word" and "word — word" become "word, word".
   - Do not change en dashes in number ranges ("2024–2025") or hyphens ("full-stack").
   - Run it on the final letter text in `CoverLetterWriter.write` (after `polish_stock_phrases`, line 406), in `rewrite` (after line 745), and in the why-interest block.
   - Remove the em dash from `_fallback_why_interest` (line 614).
   - Add a rule to both rule sets: "Do not use em dashes. Use a comma or a full stop instead."
   - Replace the em dashes in the prompt rule text and in `build_grounding_rewrite_critique` (validator lines 173 to 183) with a colon or a comma, so the model does not copy them.
   - If `resume_writer.py` has one final text step for CV bullets, run the same helper there and say so in the report. If not, say so and do not change it.

### Must not
- No real CV text, names, or letters in tests, fixtures, logs, or the report. Use made-up names (Acme Securities, AcmeCapital, Target Corp, Project Atlas, Project Beacon).
- No new LLM call. Flags use the existing grounding rewrite.
- No change to scoring, the selector, or other checks.
- Never read any `data/` folder.

### Tests (red first)
- "At Acme Securities, I built Project Beacon." is flagged when the profile employer is "Acme Securities (AcmeCapital)".
- "At AcmeCapital, I built Project Beacon." is flagged.
- Paragraph: "My role as an Analyst Programmer at Acme Securities involved root cause analysis. Using Python, I built a policy engine for Project Beacon." is flagged (second sentence).
- Paragraph with "Separately, I built Project Beacon." as the second sentence is not flagged.
- A project sentence in a different paragraph from the employer is not flagged.
- Target company: "I developed an offline search system at Target Corp through Project Atlas." is flagged for a job at Target Corp.
- "I want to contribute to Target Corp's mission." is not flagged.
- A profile whose employer is Target Corp: a project sentence "at Target Corp" is judged by the employer rule only (not the target rule).
- `remove_em_dashes`: "systems—a key aspect" gives "systems, a key aspect"; "2024–2025" and "full-stack" do not change.
- `write` and `rewrite` return text with no em dash when the model reply has one (stub LLM).
- Both rule sets contain the em dash rule; the critique text has no em dash.

### Workflow
- Scratch clone from `main` at fb008af, with its own `.venv`. Do not build on the `main` working tree (the app runs there).
- Red tests first, `--maxfail=100`. Record how many new tests failed before the code.
- Backend: black, ruff, mypy gate (0 new; never `--update`), full pytest.
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Attribution gaps and em dashes" below this brief, with the apply set.

## Agent report: Attribution gaps and em dashes

### Red test result

- Red run: `apps/backend-py/tests/unit/test_project_employer_attribution.py`
- Result before implementation: one collection error. `remove_em_dashes` did not exist. The new test module could not collect.
- New test count: 20 test bodies in the attribution test file. After implementation, all 20 passed.
- The tests cover bracketed employer names, paragraph scope, separate-work markers, different paragraphs, target-company placement, the no-project control, em dashes, write/rewrite output, prompt rules, and critique text.

### Apply set

- `apps/backend-py/src/generation/cover_letter_grounding.py`
- `apps/backend-py/src/generation/cover_letter_validator.py`
- `apps/backend-py/src/generation/cover_letter_writer.py`
- `apps/backend-py/src/generation/stock_phrase_polish.py`
- `apps/backend-py/tests/unit/test_project_employer_attribution.py`
- `tasks/active/letter-project-attribution/handoff.md` (this report)

### Backend checks

- Black: 421 files left unchanged.
- Ruff: all checks passed.
- Mypy gate: 177 known errors, 0 new. `--update` was not used.
- Full pytest: 2756 passed, 1 warning, exit 0.

### Result

- Employer name variants include the full name, text outside brackets, and text inside brackets. Names shorter than 3 characters are skipped.
- Paragraph scope carries profile employer context to later project sentences in the same paragraph, without crossing blank-line paragraph boundaries.
- The target company is checked when a project sentence places the project after `at`, `for`, `with`, or `in`. Sentences without a project remain unaffected.
- Em dashes are replaced with commas in final cover-letter text and in CV final prose text. En dashes and hyphens are unchanged.
- Both cover-letter prompt rule sets prohibit em dashes.
- The rewrite critique no longer contains em dashes.
- `resume_writer.py` already uses `polish_resume_stock_phrases` as a final CV prose step. `polish_resume_stock_phrases` now removes em dashes from summary, experience bullets, project descriptions, and project highlights.

```mermaid
flowchart TD
    L[letter] --> E[employer variants: full name, outside brackets, bracket text]
    L --> P[paragraph scope]
    P --> A{paragraph names a profile job or intern term?}
    A -- yes --> B{later project sentence is not separate and project text does not name employer?}
    B -- yes --> F[flag]
    L --> T{project sentence names target company after at, for, with, or in?}
    T -- yes --> F
    F --> R[existing grounding rewrite]
    L --> D[remove em dashes from final text]
```

No commit, push, or main working tree change was made. (Note from the reviewer: on the clone, this report replaced the whole handoff file, so only this section is copied to `main`.)
## Review: Attribution gaps and em dashes (2026-12-02)

**Result:** Ready to apply after two fixes. The reviewer made the fixes on the clone. Employer name variants, paragraph scope, the `job` argument, em dash removal in `write`, `rewrite`, the why-interest block and the CV prose polish, the em dash rule in both rule sets, and the critique text are correct. A probe confirmed that the two patterns from live check 1 are now flagged.

### Fixes
1. **The target-company rule flagged ordinary sentences.** It flagged a project sentence when the sentence named the target company and had "at", "for", "with" or "in" anywhere. A probe with made-up text flagged "Project Atlas, built with Python, aligns with Target Corp's focus on search.", "Project Atlas, which I wrote in Python, fits Target Corp well." and "My work on Project Atlas is a good fit for Target Corp's mission." Letters use such sentences often, so each would cost a rewrite and a grounding penalty. Fix: flag only "at" or "for" directly before the company name, and not a possessive ("for Target Corp's mission"). "I built Project Atlas for Target Corp." and "... at Target Corp through Project Atlas." are still flagged.
2. **A dash at the start of a line became a comma** (", Built an API"). Fix: a leading dash on a line is removed.

```mermaid
flowchart LR
    S[project sentence names the target company] --> P{"at" or "for" directly before the name?}
    P -- no --> OK[no flag]
    P -- yes --> Q{possessive, such as "for Target Corp's mission"?}
    Q -- yes --> OK
    Q -- no --> F[flag]
```

Tests: 2 new tests (4 target-company sentences, 2 leading-dash cases). Both failed before the fixes. After the fixes, all 22 attribution tests pass. Full backend checks on the clone: black, ruff, mypy gate (0 new), pytest 2758 passed.

**Apply set:** the 5 code and test files in the agent's list. For `handoff.md`, only the agent report and this review are added to the `main` copy; the clone copy is not used.
