# Notes: proofread-copy

## Observations
- 2026-12-05: the user sends the proofread results as two screenshots for each letter. A text copy removes that step.
- 2026-12-05: the panel lists "Project Employer Misattribution" as an issue, but does not show the flagged sentence, project or employer.
- 2026-12-05: the analysis PDF export exists in the backend, but the page shows only the JSON button, and the PDF shows only issue codes.

## Attempted Approaches
- None yet.

## Blockers / Questions
- None.

## Agent report: Proofread Copy and Export

Branch: `task/proofread-copy`.

Commits:

- `4ca9cb5` - test(proofread): add copy and PDF red tests.
- `524e9db` - feat(proofread): format plain-text proofread reports.
- `424eafe` - feat(proofread): copy proofread results.
- `ea10f9d` - feat(proofread): show project misattribution findings.
- `4ede08b` - feat(proofread): export analysis report text.
- `90daf4d` - docs: add proofread copy and export changelog.
- `ecb4caf` - fix(proofread): type misattribution issue.

Results:

- Red tests: the formatter, payload, panel, and PDF tests failed before implementation.
- P2: copy success and clipboard failure tests pass.
- P3: misattribution sentence, project, employer, and reason section passes.
- P4: payload `report_text` tests pass. PDF text extraction and old-payload compatibility pass.
- Frontend: `npx tsc --noEmit` passed; `npx eslint .` has 0 errors and 1 existing mock worker warning; `npx prettier --check .` passed; Vitest passed 462 tests.
- Demo build: `NEXT_PUBLIC_BASE_PATH=/job-raider npm run build:demo` passed.
- Backend: Black passed; Ruff passed; mypy gate passed with 177 known baseline errors and 0 new; full pytest passed 2781 tests.

The live user copy and paste action requires the user to generate a letter and click Copy results.

## Review fixes

Commits:

- `398b7df` - fix(proofread): move labels to lib.
- `daf11be` - fix(proofread): label recommendation status.
- `d174a46` - fix(proofread): include penalty and LLM feedback.

Checks:

- Red test: `proofread-report.test.ts` failed for status and omitted report groups before fix 2 and fix 3.
- Frontend TSC: passed.
- Frontend ESLint: 0 errors and 1 existing mock worker warning.
- Frontend Prettier: passed.
- Frontend Vitest: 462 tests passed.
- Backend Black: passed.
- Backend Ruff: passed.
- Backend mypy gate: 177 baseline, 0 new.
- Backend pytest: 2781 passed.

## Live check (2026-12-11)
The user generated one letter and clicked "Copy results". The pasted text had all report parts: status ("Ready to send"), the overall score and the structure, content and tone scores, word and paragraph counts, the issue list, the ungrounded sentence, the penalty line, and the checklist with the referenced projects. The user did not need screenshots. The letter text is not copied here.

```mermaid
flowchart LR
    L[Live letter] --> C[Copy results]
    C --> P[Plain-text report pasted in chat]
    P --> R[Review without screenshots]
```
