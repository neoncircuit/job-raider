# Scratchpad & Notes

## Observations
- archify 3.3.4 code analysis of `apps/backend-py` (2026-12-06): 222 files, 180 findings (1 error, 66 warnings, 113 info). Tests, generated files and `data/` folders were excluded.
- A fresh-process import of `src.llm`, `src.llm.claude_client`, `src.metrics` and `src.utils.logger` worked for each module on 2026-12-06. The cycle is a risk for the future, not a failure now.
- The second cycle that archify found (`src/linkedin` and `src/submission`) is not in scope. Its return path is a function-level import in `submission/submitter.py:234-237`, which runs only when the function is called.

## Attempted Approaches
- A type-only import (`TYPE_CHECKING`) in `utils/cache.py` was rejected: the cache makes `LLMResponse` objects at run time (line 48).

## Blockers / Questions
-
