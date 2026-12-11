# Notes: Scripts Lint

## Observations

- Script lint has not been included in CI targets.

## Agent report: Scripts Lint

### Changed scripts

- `apps/backend-py/scripts/check_ollama_models.py`: sorted `Dict, List` typing imports and removed an unnecessary f-string prefix.
- `apps/backend-py/scripts/review_phase_c_real_jds.py`: added `# noqa: E402` to imports after `sys.path.insert`, and sorted the import block.
- `apps/backend-py/scripts/scan_catalog_phase_c.py`: added `# noqa: E402` to the import after `sys.path.insert` and formatted the file with Black.

### CI and target changes

- `.github/workflows/ci.yml`: Black and Ruff now check `scripts/`.
- `Makefile`: lint and format targets now check `scripts/`.
- `README.md`: Ruff example now checks `scripts/`.
- `docs/conventions.md`: backend Black and Ruff examples now check `main.py scripts/ src/ tests/`.

### Checks

- Black: passed for `main.py scripts/ src/ tests/`.
- Ruff: passed for `main.py scripts/ src/ tests/`.
- Full pytest: 2773 passed.

## Closure (2026-12-11)

```mermaid
flowchart LR
    C[Change on origin/main] --> R[Folder review 2026-12-11]
    R --> U[User: close all five]
    U --> A[Archived]
```

- The user closed this task on 2026-12-11 during a review of active folders that were not listed in `tasks/todo.md`.
- The change was complete and on `origin/main`; nothing was open.
