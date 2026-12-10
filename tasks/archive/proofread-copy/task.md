# Task: Proofread Results Copy and Export

## Goal
Let the user copy the proofread results as plain text with one click, and export them in the analysis PDF. Then the user can paste the full results into a chat, and does not need screenshots.

## Constraints & Context
- Branch: `task/proofread-copy` in the main checkout. Do not make a clone or a worktree. Do not make a new `.venv` or `node_modules`.
- The proofread panel is `apps/frontend-ts/src/components/cover-letter-validation.tsx` (`CoverLetterValidationDisplay`). It shows the issue labels, the finding lists (`ungrounded_sentences`, `unsupported_overclaims`, `claim_overclaims`, `fabricated_technologies`, the duration and percent findings) and the checklist chips.
- The panel does not show `details.project_employer_misattribution` today. Each item has `sentence`, `project`, `employer` and `reason`. The user sees the issue label, but not the sentence.
- The letter card copy button (`handleCopy` in `apps/frontend-ts/src/components/cover-letter/cover-letter-result.tsx`) is the pattern for the copy button: "Copy", then "Copied".
- The analysis export already exists: `exportAnalysisMutation("json" | "pdf")` in `apps/frontend-ts/src/lib/hooks/use-cover-letter-page.ts`, the payload from `buildCoverLetterAnalysisExport` (`src/lib/cover-letter-analysis-export.ts`), and the backend `POST /api/cover-letter/export-analysis` with `CoverLetterAnalysisFormatter` (`apps/backend-py/src/generation/cover_letter_analysis_formatter.py`). The page shows only the JSON button. The PDF "Proofread" section shows only the score and the issue codes.
- DOCX export of the results is out of scope. Plain text and the PDF are sufficient.
- Use made-up names in tests only (for example Acme Securities, Project Atlas, Beacon Labs). Do not use real CV text, names, employers or projects.
- Docstrings with description, arguments and returns on all new functions. Documentation in ASD-STE100 Simplified Technical English, no emojis.

## Plan

```mermaid
flowchart TD
    V[CoverLetterValidation] --> F[formatProofreadReport: one plain-text report]
    F --> C[Copy results button in the panel header]
    C --> CB[Clipboard]
    F --> P[Analysis payload: proofread.report_text]
    P --> B[Backend PDF: Proofread section prints report_text]
    V --> M[Panel: new section for misattributed sentences]
```

| Step | Change |
|---|---|
| P1 | New pure function `formatProofreadReport(validation, job?)` in `apps/frontend-ts/src/lib/proofread-report.ts`. It returns plain text with: status label and score; structure, content and tone scores; word and paragraph count; the issue labels (use the same labels as the panel: export `issueLabel` and reuse it, do not copy it); each finding group that is not empty, with its sentences and its words, project, employer or reason; the misattribution findings; the checklist (company, role, closing, referenced projects); the reviewer feedback when present. Omit empty groups. Do not include the letter text. |
| P2 | A "Copy results" button in the "Proofread Result" card header. It copies `formatProofreadReport(...)` to the clipboard, shows "Copied" for a short time, and shows an error toast if the clipboard write fails. |
| P3 | A new panel section for `project_employer_misattribution`: label "Project placed at the wrong employer", each sentence, then "Project: X. Employer: Y." and the reason when present. Use the same style as the "Claim not on your CV" section. |
| P4 | Add `report_text` to the `proofread` object of the analysis payload (from P1). Add an "Export analysis PDF" button beside "Export full analysis" (it calls `exportAnalysisMutation.mutate("pdf")`). In `CoverLetterAnalysisFormatter._build_pdf`, when `proofread.report_text` is present, print it line by line in the "Proofread" section (escaped), after the score line. Old payloads without `report_text` keep the current output. |
| P5 | CHANGELOG line under Unreleased. |

## Acceptance Criteria
- [x] Red tests first: `formatProofreadReport` (all groups, empty groups omitted, misattribution project and employer present, no letter text); the copy button writes the report and shows "Copied"; the clipboard failure shows an error; the misattribution section renders sentence, project and employer; the payload has `proofread.report_text`; the backend PDF test finds the report text and still works without it.
- [x] Run the new tests and see them fail before the change.
- [x] Frontend checks pass: `npx tsc --noEmit`, `npx eslint .` (no new warnings), `npx prettier --check .`, `npx vitest run`.
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest.
- [x] The demo build still works (the copy button works in the demo; the PDF button may show the existing "not in demo" message).
- [x] The user generates one letter, clicks "Copy results", and pastes the result into the chat. (Requires the user to perform the live action.) Result (2026-12-11): passed. Details are in `notes.md`.

## Status
`done` (2026-12-11, the user pasted the "Copy results" output of a live letter)
