# Scratchpad & Notes

## Observations
- archify 3.3.4 code analysis of `apps/backend-py` (2026-12-06): 222 files, 180 findings (1 error, 66 warnings, 113 info). Tests, generated files and `data/` folders were excluded.
- A fresh-process import of `src.llm`, `src.llm.claude_client`, `src.metrics` and `src.utils.logger` worked for each module on 2026-12-06. The cycle is a risk for the future, not a failure now.
- The second cycle that archify found (`src/linkedin` and `src/submission`) is not in scope. Its return path is a function-level import in `submission/submitter.py:234-237`, which runs only when the function is called.

## Attempted Approaches
- A type-only import (`TYPE_CHECKING`) in `utils/cache.py` was rejected: the cache makes `LLMResponse` objects at run time (line 48).

## Blockers / Questions
- archify is not installed in this environment. The reviewer runs it and confirms that the `coupling/import-cycle` error at `src/llm/__init__.py:29` is gone.

## Review
The branch is `task/llm-import-cycle`. The code is in this checkout. It is not merged and it is not pushed.

```mermaid
flowchart LR
    R[Red test fails] --> M[Move cache into llm]
    M --> U[utils no longer imports llm]
    U --> T[Fresh imports pass]
    T --> A[Reviewer runs archify]
```

### Change
`git mv` moved `src/utils/cache.py` to `src/llm/cache.py`. The cache imports `LLMResponse` and `Message` from `.base`. The router imports `ResponseCache` from `.cache`. `src/utils/__init__.py` no longer imports or exports the cache. `docs/api.md` uses `src.llm.cache`. The cache and the router keep the same behaviour. The router cache test file is unchanged.

### Red test
On the old code, `tests/unit/test_import_cycles.py` failed for `src.utils` and `src.utils.logger`: both fresh processes reported `loaded_llm=True`. The other four imports succeeded.

A plain `import src.utils` also loads `src.llm` through `src/__init__.py`. That file imports the application, and the application imports the llm package. The cycle check therefore registers `src` first, so `src/__init__.py` does not run. The check then shows whether `src.utils` itself loads `src.llm`. After the move, that check reports `loaded_llm=False`. `import src.llm`, `import src.llm.router` and `import src.utils` each succeed in a fresh process.

### Search
`git grep utils.cache -- apps/backend-py` finds no tracked match. `CHANGELOG.md` does not contain that string. A raw `grep -rn` of `apps/backend-py` also matches files inside `.venv` (Playwright and ReportLab). Those files are not project source.

### Backend checks
- black --check: pass (440 files unchanged)
- ruff check: pass
- mypy gate: pass, 177 known errors, 0 new. The gate also reported that 5 baseline errors are no longer present. The baseline file was not updated.
- full pytest: 2800 passed in 127.24s, with 2 warnings

### Archify
archify is not available here. The reviewer runs it again. The expected result is that the `coupling/import-cycle` error at `src/llm/__init__.py:29` is gone. The linkedin and submission cycle stays out of scope.

### Reviewer check (2026-12-06)
- The reviewer ran black, ruff (CI paths), the mypy gate (0 new) and the full pytest (2800 passed) on the branch.
- The `src.utils` and `src.utils.logger` imports on the `main` code, without `src/__init__.py`, failed with `ImportError: cannot import name 'ResponseCache' from partially initialized module 'src.utils.cache'`. The cycle was real.
- archify on the branch: the `coupling/import-cycle` error at `src/llm/__init__.py:29` is gone (180 to 179 findings). The cycle through `api/settings.py` and `llm/router.py` went from 16 files to 10. The other 5 cycle warnings did not change.
- Merged to `main` and pushed as `a4acf1a`. CI passed.
