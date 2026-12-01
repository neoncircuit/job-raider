# Handoff: cv-target-keywords

## Brief: Job-title targets from the CV (2026-12-01)

**State:** `main` is at 9fb91bd. Read `task.md` in this folder first.

```mermaid
flowchart TD
    A[POST /api/profile/suggest-targets] --> B[load active profile: skills, projects, education, summary]
    B --> C[LLM: 5 to 8 job titles, JSON only]
    C --> D{title rule passes for at least 3?}
    D -- yes --> E[keep passing titles, dedupe, max 8]
    D -- no --> G[fallback titles from skills map]
    E --> H[reply: suggestions, source llm or fallback]
    G --> H
    H --> I[Profile page: Suggest from CV fills the Keywords box, unsaved]
    U[resume upload] --> C
```

### Scope
1. **One suggestion function,** for example `suggest_target_titles(profile, llm_router) -> TargetSuggestion` in a new module such as `src/extractors/target_titles.py`.
   - Input: the parsed profile only (skills, project names and technologies, education degree and major, summary). Do not read the CV file again, and do not log CV text.
   - Prompt: return JSON `{"titles": [...]}` with 5 to 8 job titles that employers put in job postings, for the candidate's career stage (entry level for a graduate). Give good and bad examples. Good: "Software Engineer", "AI Engineer", "Machine Learning Engineer", "Data Engineer", "Backend Engineer". Bad: "Computer Science", "AI Systems", "Agent Memory Pipelines" (topics or project names). No seniority words such as Senior, Lead or Principal.
   - **Title rule** (in code, not the model): keep a title only when its last word is a role noun from a constant list (Engineer, Developer, Analyst, Scientist, Researcher, Architect, Specialist, Consultant, Associate, Administrator, Designer, Programmer, and the like, plus "Intern"). Remove titles with seniority words. Trim, dedupe case-insensitively, and keep at most 8.
   - **Fallback:** when fewer than 3 titles pass, build titles from a small constant map of skills to titles. For example: Python or FastAPI give "Backend Engineer" and "Software Engineer"; SQL or pandas give "Data Analyst"; PyTorch, LLM or RAG give "AI Engineer" and "Machine Learning Engineer". Always include "Software Engineer" for a computing degree. Reply with `source: "fallback"`.
   - An LLM error or bad JSON uses the fallback. Do not raise an error to the user.
2. **Upload uses it.** In `resume_parser.py`, after parsing, set `target_job.keywords` from `suggest_target_titles`. The other `target_job` fields stay as the parser gives them. Update the prompt text at line 452 to match, or remove the keywords field from that prompt. Say which in the report.
3. **Endpoint.** `POST /api/profile/suggest-targets` returns `{suggestions: [...], source: "llm" | "fallback"}` for the active profile. It does not save. It returns 404 when there is no active profile. Use the same auth and rate limit as the other profile routes.
4. **Profile page.** In `JobTargetsEditor` (`apps/frontend-ts/src/components/job-targets-editor.tsx`), add a "Suggest from CV" button next to Keywords.
   - A click calls the endpoint and replaces the Keywords box text with the suggestions (comma list). This is not saved.
   - Show the line "Suggested from your CV. Edit, then save." When `source` is fallback, also show "Made from your skills list."
   - The user saves with the existing Save button.
   - Show a loading state and an error message.
5. **Docs.** In `docs/usage.md`, where profile targets are described, add "Suggest from CV", and say that "Use profile targets" copies these keywords into the run form. STE, mermaid, no emojis.

### Must not
- No change to scoring weights, the profile filter rules, or the company-sites source.
- Never save targets without the user's click on Save.
- No CV text, names or contact details in tests, fixtures, logs or the report. Fixtures use a made-up profile.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.

### Tests (red first)
- Title rule: keeps "Software Engineer", "AI Engineer", "Data Analyst"; drops "Computer Science", "AI Systems", "Agent Memory Pipelines", "Senior Software Engineer"; dedupes; keeps at most 8.
- A recorded LLM reply with good titles gives `source: "llm"`.
- A recorded LLM reply with topics only gives `source: "fallback"` and titles from the skills map.
- An LLM error and bad JSON give the fallback.
- The upload path sets `target_job.keywords` from the suggestion (stub LLM).
- Endpoint: 200 with suggestions and no change to the stored profile; 404 with no active profile.
- Frontend: the button fills the box without saving; Save sends the edited keywords; the fallback line shows; the error message shows.

### Live check (agent)
Run the suggestion once against the active profile on the local model (`qwen2.5:7b` or the configured default), through the running API. Report only the returned titles and `source`. Do not copy CV content into the report.

### Workflow
- Scratch clone from `main` at 9fb91bd, with its own `.venv` and `node_modules`. Do not build on the `main` working tree (the app runs there).
- Red tests first, `--maxfail=100`. Record how many new tests failed before the code.
- Backend: black, ruff, mypy gate (0 new; never `--update`), full pytest. Frontend with `. ~/.nvm/nvm.sh`: eslint, `tsc --noEmit`, vitest, prettier check, `npm run build`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push. Add "Agent report: Job-title targets" below this brief, with the apply set.

### Agent report: Job-title targets

**Scratch clone:** `~/scratch/cv-target-keywords` at `9fb91bd`.

**Red phase:** 9 new tests in `tests/unit/test_target_titles.py` (plus 3 frontend tests). All failed or errored before implementation.

**Resume parser prompt:** `target_job.keywords` in the LLM prompt is now `[]`. An IMPORTANT line says keywords are filled after parsing. The model no longer suggests keywords during structured resume parse.

**Checks (scratch clone):**

| Check | Result |
|---|---|
| black / ruff (touched backend) | pass |
| `scripts/mypy_gate.py` | pass (0 new) |
| pytest | 2730 passed |
| eslint / tsc / vitest / prettier / build | pass (440 vitest) |

**Live check:** API on `127.0.0.1:8000` was not reachable from the agent environment. No titles reported.

**Apply set:**

- `apps/backend-py/src/extractors/target_titles.py` (new)
- `apps/backend-py/src/extractors/resume_parser.py`
- `apps/backend-py/src/api/routes/profile.py`
- `apps/backend-py/tests/unit/test_target_titles.py` (new)
- `apps/backend-py/tests/unit/test_structured_resume_parsing.py` (stub title step in parse tests)
- `apps/frontend-ts/src/lib/api/profile.ts`
- `apps/frontend-ts/src/components/job-targets-editor.tsx`
- `apps/frontend-ts/tests/components/job-targets-editor.test.tsx`
- `docs/usage.md`

**Not done:** no commit, no push, no apply to `main` working tree.

## Review: Job-title targets (2026-12-01)

**Result:** Ready to apply after one fix. The reviewer made the fix on the clone. The title rule, the LLM call with a schema, the fallback when the model fails, the endpoint (no save, 404 with no profile), the upload hook and the Profile button are correct. No CV text is in the tests or the report.

### Fix
1. **The skills fallback matched parts of words.** It joined all skill names and searched for each term as a substring. A probe with made-up skills showed that "Cloud Storage" and "Drag and drop UI" both gave "AI Engineer" and "Machine Learning Engineer", because "rag" is inside those words. Fix: match each term as a whole word or phrase within each skill name (`_skill_has_term`). "postgresql" and "mysql" are now listed, because "sql" no longer matches inside them.

```mermaid
flowchart LR
    S[skill name] --> W{term is a whole word or phrase?}
    W -- yes --> T[add the titles for that term]
    W -- no --> N[no titles from this term]
```

Tests: 2 new tests (part of a word does not match; RAG, PostgreSQL and Node.js still match). Before the fix, the part-of-word test failed. After the fix, all 11 target title tests pass. Full backend checks on the clone: black, ruff, mypy gate (0 new), pytest 2732 passed. The targets editor frontend test passes.

### Notes
- **Live check not done yet.** The agent got 404 because the running backend on `main` does not have the new route. After apply and a backend restart, the reviewer calls `POST /api/profile/suggest-targets` through the app and reports only the titles and `source`.
- `parse_text` now makes a second LLM call for the titles. This also runs in the resume analyze route, which does not use the targets. The cost is small and is accepted for now.
- A title with a level number, such as "Software Engineer II", is dropped by the rule. This is acceptable for entry-level suggestions.

**Apply set:** the agent's list above.

## Follow-up: fixed title list (2026-12-01, reviewer)

**Live check 1 (after apply):** the model returned titles that passed the role-noun rule but were CV topics with a role noun added: "AI Reliability Engineer", "Agent Memory Pipeline Developer", "Model Evaluation Specialist", "AI Systems Engineer", "Backend Developer". Few postings use these titles.

**Change:** suggestions now come only from `COMMON_JOB_TITLES` (29 entry-level titles). The prompt lists them, the response schema limits each title to that list (`enum`), and `filter_job_titles` keeps only list titles in the list spelling. The role-noun rule is removed. 4 new tests failed before the change; 27 parser and title tests pass after it; full backend checks pass (pytest 2736).

```mermaid
flowchart LR
    M[model picks titles] --> L{on COMMON_JOB_TITLES?}
    L -- yes --> K[keep, list spelling]
    L -- no --> D[drop]
    K --> F{3 or more kept?}
    F -- no --> S[skills fallback, list titles only]
```

**Live check 2 (two calls, same result, `source: llm`):** Backend Engineer, Full Stack Developer, Software Engineer, DevOps Engineer, AI Engineer.
