# Task: Add Scripts to Black and Ruff CI Targets

## Goal

Fix backend script lint errors and include `scripts/` in local and CI lint targets.

## Acceptance Criteria

- `apps/backend-py`: `black --check main.py scripts/ src/ tests/` passes.
- `apps/backend-py`: `ruff check main.py scripts/ src/ tests/` passes.
- Full pytest passes.
- The report lists each changed script and its change.
- CI lint, Makefile, or documentation targets include `scripts/` where applicable.

```mermaid
flowchart LR
  S[Script lint errors] --> F[Fix imports and formatting]
  F --> C[Add scripts to CI and targets]
  C --> V[Black, Ruff, pytest pass]
```

## Status
`done` (2026-12-11, closed by the user; commit 116f088 is on `origin/main`, and the agent report in notes.md lists the checks that passed)
