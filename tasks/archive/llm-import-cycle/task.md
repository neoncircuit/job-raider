# Task: LLM Import Cycle

## Goal
Remove the module-scope import cycle between `src/llm`, `src/metrics` and `src/utils`. The response cache moves into the `llm` package, so `utils` no longer imports `llm`.

## Constraints & Context
- Branch: `task/llm-import-cycle` in the main checkout. Do not make a clone or a worktree. Do not make a new `.venv` or `node_modules`.
- Source: archify code analysis (2026-12-06), finding `coupling/import-cycle`, severity error, at `src/llm/__init__.py:29`. It reports an 11-file cycle.
- The cycle (all paths below are in `apps/backend-py/src`):
  1. `llm/__init__.py:29` imports `.claude_client`.
  2. `llm/claude_client.py:18` imports `..metrics.cost_tracker`. This runs `metrics/__init__.py`.
  3. `metrics/cost_tracker.py:22` imports `..utils.logger`. This runs `utils/__init__.py`.
  4. `utils/__init__.py:13` imports `.cache`.
  5. `utils/cache.py:19` imports `..llm.base`. This closes the cycle.
- Today every module in the cycle imports without an error, because `llm/__init__.py` imports `.base` before `.claude_client`. If the import order changes, or if a new entry point imports `src.utils` first, a module can load when it is only partly initialized. The change prevents this. It is not a fix for a live failure.
- Usage facts (checked 2026-12-06):
  - `utils/cache.py` uses `LLMResponse` at run time (line 48), not only in type hints. A type-only import is therefore not sufficient.
  - The only code that imports the cache is `llm/router.py:26` (`from ..utils.cache import ResponseCache`).
  - `utils/__init__.py` re-exports `CacheEntry`, `ResponseCache` and `get_cache` (lines 13 and 26 to 28). No code imports them from `src.utils`.
  - The test `tests/unit/test_router_response_cache.py` covers the router cache.
- Do not change the behaviour of the cache or the router. This task only moves code and changes imports.
- Do not add a compatibility re-export of the cache in `src/utils`. A re-export brings the cycle back.
- Docstrings with description, arguments and returns on any function that you change. Documentation in ASD-STE100 Simplified Technical English, no emojis.

## Plan

```mermaid
flowchart LR
    subgraph Before
        A1[llm/__init__] --> B1[llm/claude_client]
        B1 --> C1[metrics/cost_tracker]
        C1 --> D1[utils/__init__]
        D1 --> E1[utils/cache]
        E1 --> A1
    end
    subgraph After
        A2[llm/__init__] --> B2[llm/claude_client]
        B2 --> C2[metrics/cost_tracker]
        C2 --> D2[utils/__init__ without cache]
        R2[llm/router] --> E2[llm/cache]
        E2 --> F2[llm/base]
    end
```

| Step | Change |
|---|---|
| C1 | Write the red test first (see the acceptance criteria). |
| C2 | Move `src/utils/cache.py` to `src/llm/cache.py` with `git mv`, so the history follows the file. Change its import to `from .base import LLMResponse, Message`. |
| C3 | In `src/llm/router.py`, change the import to `from .cache import ResponseCache`. |
| C4 | In `src/utils/__init__.py`, remove the `.cache` import and the three names from `__all__`. |
| C5 | Find all other references to `src.utils.cache` or `utils.cache` (code, tests, `mock.patch` strings, docs) and update them. |
| C6 | CHANGELOG line under Unreleased. |

## Acceptance Criteria
- [x] Red test first, in `tests/unit/test_import_cycles.py`: for each of `src.utils`, `src.utils.logger`, `src.metrics` and `src.llm.claude_client`, import it in a fresh Python process (`subprocess`, `sys.executable -I`) and assert that `src.llm` is not in `sys.modules` after the import of `src.utils` or `src.utils.logger`. Run it and see it fail before the change.
- [x] After the change the new test passes, and `import src.llm`, `import src.llm.router` and `import src.utils` each work in a fresh process.
- [x] `grep -rn "utils.cache" apps/backend-py` finds no match outside `CHANGELOG.md`.
- [x] `tests/unit/test_router_response_cache.py` passes without a change to its assertions (only import paths may change).
- [x] Backend checks pass: black, ruff, mypy gate (0 new errors; never `--update`), full pytest.
- [x] Report the archify result again if it is available to you; otherwise state that the reviewer will run it. Expected: the `coupling/import-cycle` error at `src/llm/__init__.py:29` is gone.

## Status
`done` (2026-12-06: merged and pushed as a4acf1a, CI passed; archify on the branch: the import-cycle error is gone, 180 to 179 findings)
