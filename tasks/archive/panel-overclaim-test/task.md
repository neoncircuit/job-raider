# Task: Test Unsupported-Overclaim Proofread Panel

## Goal

Add Vitest and Testing Library coverage for `unsupported_overclaims` in the cover-letter proofread panel.

## Acceptance Criteria

- The section shows each unsupported sentence and each unsupported word.
- The `unsupported_overclaim` issue label reads `Claim not on your CV`.
- The no-issues message is absent when only unsupported-overclaim details are present.
- ESLint, TypeScript, Vitest, and Prettier pass.

```mermaid
flowchart LR
  V[Validation result] --> P[Proofread panel]
  P --> S[Unsupported sentences and words]
  P --> L[Plain issue label]
  P --> N[No false no-issues message]
```

## Status
`done` (2026-12-11, closed by the user; commit 76e9e96 is on `origin/main`, and the agent report in notes.md lists the checks that passed)
