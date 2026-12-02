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
