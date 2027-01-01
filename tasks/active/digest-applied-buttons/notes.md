# Notes: Applied Buttons in the Telegram Digest

## Red tests (step 1)

Before implementation: **10** tests collected, **9** failed, **1** passed (`test_attach_skips_without_jobs` only needs the script file).

## H0 / n8n checks (from task.md)

Recorded in `task.md` and prior notes (2027-01-01): n8n cannot vary buttons per job count; tap handling stays in `telegram_taps.py`.

## R6 memory

Accelerated listen loop (600 updates): RSS growth **0** bytes (threshold 80 MB).

## Checks

| Check | Result |
|---|---|
| black (`telegram_taps.py`) | pass |
| ruff (backend scope) | pass |
| mypy gate | 0 new |
| pytest | full suite pass |
| `bash -n morning.sh` / `taps.sh` | pass |

## Commit

(Fill hash after commit.)

## Review

(Reviewer fills in R7 live test.)