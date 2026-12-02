# Handoff: usability-follow-ups

## Brief for opencode: Usability follow-ups (2026-12-02)

**State:** `main` is at c5c2e35. Read `task.md` in this folder first. Three small changes: two frontend, one backend.

```mermaid
flowchart TD
    J[Job details with a shown letter] --> G[Generate again button]
    G --> M[same generate mutation, same deep setting]
    M --> R[new letter replaces the cached letter]
    T[target_titles.py] --> Z[temperature 0]
    P[Use profile targets switch] --> H[help line: copies Job Targets from Profile, with link]
```

### Scope
1. **Generate again** (`apps/frontend-ts/src/components/jobs/job-detail.tsx`):
   - In the shown "Cover Letter" box (around line 427, next to the Copy button), add a "Generate again" button.
   - A click runs the existing `generateCoverLetter.mutate({ id: job.job_id, job, deep: deepCheck })`. On success, `useGenerateCoverLetter` already replaces the cached letter (`use-jobs.ts`, line 400), so the new letter is shown.
   - While the mutation runs, disable the button and show the existing "Writing cover letter…" progress. Keep the old letter on screen until the new one arrives. On an error, keep the old letter and show the existing error toast.
   - Do not change the backend route or the cache key.
2. **Repeatable suggestions** (`apps/backend-py/src/extractors/target_titles.py`, line 262): change `temperature=0.2` to `temperature=0`. Update the module docstring if it names the temperature.
3. **Help line under "Use profile targets":**
   - Pipeline page (`apps/frontend-ts/src/app/pipeline/page.tsx`, line 272 to 293): when `hasKeywords` is true, show one short line next to or under the switch: "Copies your saved Job Targets from the Profile page." with "Profile page" as a link to `/profile`. Keep the existing line for the case with no keywords.
   - Jobs page search bar (`apps/frontend-ts/src/components/jobs/search-bar.tsx`, line 142): the same line, if the switch there has the same meaning. Say in the report what you found.
   - Short text, muted style, the same as the existing hint (`text-xs text-muted-foreground`).

### Must not
- No change to the letter writer, the letter checks, scoring, or the backend letter route.
- No new state that saves letters to disk.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.

### Tests (red first)
- Job details: with a cached letter, "Generate again" is shown; a click calls the generate API again with the same `deep` value; the new content replaces the old content.
- Job details: during the second request, the button is disabled and the old letter stays visible; on an error, the old letter stays.
- `target_titles.py`: the LLM call uses `temperature=0` (check the stub router call arguments).
- Pipeline page: with saved keywords, the help line and the Profile link are shown; without keywords, the existing "Set keywords on Profile" line is shown.
- Jobs search bar: the same, if the line is added there.

### Workflow
- Scratch clone from `main` at c5c2e35, with its own `.venv` and `node_modules`. Do not build on the `main` working tree (the app runs there).
- Red tests first. Record how many new tests failed before the code.
- Backend: black, ruff, mypy gate (`apps/backend-py/scripts/mypy_gate.py`, 0 new errors; never run it with `--update`), full pytest.
- Frontend with `. ~/.nvm/nvm.sh`: eslint, `tsc --noEmit`, vitest, prettier check, `npm run build`.
- Run WSL commands through script files, not inline `wsl.exe bash -c`.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or any `data/` folder contents.
- No commit and no push.
- **Add your report as a new section at the end of this file.** Do not delete or rewrite the sections above it. Title: "Agent report: Usability follow-ups", with the apply set.

## Agent report: Usability follow-ups

### Red test result

- Backend: 1 new test assertion failed for `temperature=0`; 14 existing target-title tests passed.
- Frontend: 4 new tests failed and 30 focused tests passed:
  - Job details: 2 tests failed for the missing Generate again button and disabled state.
  - Search bar: 1 test failed for the missing help line.
  - Pipeline page: 1 test failed for the missing help line.
- The no-keywords hint tests passed, and the existing search-bar behavior stayed intact.

### Apply set

- `apps/frontend-ts/src/components/jobs/job-detail.tsx`
- `apps/backend-py/src/extractors/target_titles.py`
- `apps/frontend-ts/src/app/pipeline/page.tsx`
- `apps/frontend-ts/src/components/jobs/search-bar.tsx`
- `apps/frontend-ts/tests/components/job-detail.test.tsx`
- `apps/frontend-ts/tests/components/search-bar-profile-targets.test.tsx`
- `apps/frontend-ts/tests/components/search-bar-source-list.test.tsx`
- `apps/frontend-ts/tests/app/pipeline/page.test.tsx`
- `apps/backend-py/tests/unit/test_target_titles.py`
- `tasks/active/usability-follow-ups/handoff.md` (this report)

### Backend checks

- Target-title unit tests: 15 passed.
- Full pytest: 2758 passed, 1 warning, exit 0.
- Black: 421 files left unchanged.
- Ruff: all checks passed.
- Mypy gate: 177 known errors, 0 new; `--update` was not used.

### Frontend checks

- Focused tests: 34 passed.
- Full vitest: 79 test files and 447 tests passed.
- ESLint: exit 0.
- TypeScript: `tsc --noEmit`, exit 0.
- Prettier: all files matched the code style.
- Next.js build: exit 0.

### Result

- Job details now show Generate again next to Copy for a displayed cover letter. The button uses the existing generate mutation, the same job ID, and the same deep setting. It stays disabled while the mutation runs. The existing cached letter remains visible until the new result replaces it.
- Target-title suggestions now call the LLM with `temperature=0`.
- The Pipeline page and Jobs search bar show the same help text when saved profile targets exist: "Copies your saved Job Targets from the Profile page." Both link to `/profile`.
- The existing no-keywords hint stays on both controls.
- No backend cover-letter route or cache key changed.

```mermaid
flowchart TD
    J[Job details with a shown letter] --> G[Generate again button]
    G --> M[same generate mutation, same deep setting]
    M --> R[new letter replaces the cached letter]
    T[target_titles.py] --> Z[temperature 0]
    P[Use profile targets switch] --> H[help line: copies Job Targets from Profile, with link]
```

No commit, push, or main working tree change was made.

## Review: Usability follow-ups (2026-12-02)

**Result:** Ready to apply with no changes.
- "Generate again" reuses the existing mutation with the same job and deep setting. The old letter stays visible during the new request and after an error (the cache changes only on success). The existing progress line shows during the request.
- `target_titles.py` calls the model with `temperature=0`.
- The help line shows on the Pipeline page and the Jobs search bar when saved targets exist; the no-keywords hint is unchanged.
- Tests cover each item, including the error case.

Reviewer checks on the clone: the 4 changed frontend test files (34 tests) and the target title tests (15) pass; eslint, `tsc --noEmit` and prettier pass on the changed files. The agent ran the full suites (backend pytest 2758, vitest 447) and `npm run build`.

The clone was made from c5c2e35, before the brief commit, so the agent's report was in a new file on the clone. Only the report section is copied to `main`.

**Apply set:** the 9 code and test files in the agent's list; for `handoff.md`, only the report and this review are added to the `main` copy.
