# Task: Wake the Laptop for the Morning Digest

## Goal
The n8n morning digest arrives at 10:00 on working days without the user. A Windows scheduled task wakes the laptop from sleep at 09:50 and starts what the digest needs. The user does not need to be awake or to leave a terminal open.

## Context
- The n8n digest is in `tasks/archive/n8n-digest/`. Checks L1 to L3 passed on 2026-12-13. Check L4 (the scheduled run) moves to this task as W3.
- At the schedule time, four things must be true: the laptop is awake, WSL runs, the n8n service runs, and the backend runs on `127.0.0.1:8000`. Today the user must start all of them by hand.
- User decisions (2026-12-13):
  - Digest time 10:00, Monday to Friday (one hour after a usual 09:00 work start). It was 08:00.
  - A Windows Task Scheduler task with "Wake the computer to run this task" starts the services.
- Facts checked on 2026-12-13: WSL 3.0.5. `scripts/dev.sh api` starts the backend with `uvicorn` on `127.0.0.1` and loads `apps/backend-py/.env` with `--env-file`. Ollama is a systemd service and starts with WSL. The n8n service is `job-raider-n8n` (systemd user unit, written by `automation/n8n/n8n.sh up`).

```mermaid
flowchart LR
    T[Windows task, Mon-Fri 09:50<br/>wake the computer] --> W[wsl.exe runs automation/wake/morning.sh]
    W --> B{Backend answers on 8000?}
    B -- yes --> N[Start n8n service if stopped]
    B -- no --> A[Start headless backend unit] --> N
    N --> K[Keep WSL open until 10:50]
    K --> S[n8n schedule fires at 10:00]
    S --> M[Telegram digest]
    K --> X[Stop the backend only if this script started it]
```

## Plan (fixed before any code change)
| Part | Change |
|---|---|
| D1 | `automation/wake/morning.sh` (bash, `set -euo pipefail`). Steps: (1) if `http://127.0.0.1:8000/api/health` answers 200, start no backend; else start the backend as the systemd user unit `job-raider-api` with the same command and env file as `scripts/dev.sh api`, without reload, on port 8000 only, and wait up to 90 s for health 200; (2) run `automation/n8n/n8n.sh up` if `job-raider-n8n` is not active, and wait up to 60 s for `/healthz` 200; (3) stay in the foreground until the end time (default 10:50, setting `WAKE_UNTIL`), so that WSL stays open; (4) at the end, stop `job-raider-api` only if step 1 started it; leave n8n running. Write each step with a time stamp to a log file under `automation/wake/logs/` (not tracked). On a failed step, log it and go on to the wait, so that the n8n "backend not running" message can still go out. |
| D2 | `automation/wake/make_task.sh` writes `automation/wake/out/job-raider-digest.xml` (not tracked): a Task Scheduler task definition with a weekly trigger Monday to Friday at 09:50, `WakeToRun` true, `StartWhenAvailable` false, `LogonType` `InteractiveToken` (no stored password), `RunLevel` `LeastPrivilege`, `ExecutionTimeLimit` 2 hours, and one action that runs `wsl.exe -d <distro> -- bash -lc "<repo>/automation/wake/morning.sh"` with no visible window (for example through `conhost.exe --headless`; the agent confirms the method in Microsoft's documentation and writes the URL in `notes.md`). When the user is at the laptop, no console window appears, so it cannot be closed by mistake. The script fills in the distro name and the repo path when it runs. Tracked files hold no host path. The script prints the `schtasks` import command for the user; it does not run it. |
| D3 | `automation/n8n/morning-digest.json`: the Schedule Trigger is 10:00, Monday to Friday. In the same change, set "Append n8n Attribution" to off in the 6 Telegram nodes (user request after L1: the footer adds a tracking link). |
| D4 | Makefile: `make wake-task` runs `make_task.sh`. Add it to `make help`. `.gitignore`: `automation/wake/out/` and `automation/wake/logs/`. |
| D5 | Guard tests in `apps/backend-py/tests/unit/test_n8n_workflow.py` (or a new `test_wake_task.py`): the Schedule Trigger is 10:00 Monday to Friday; every Telegram node has attribution off; `morning.sh` and `make_task.sh` hold no host path and no secret; the generated XML (made in a temporary folder by the test) is well-formed, has `WakeToRun` true, `InteractiveToken`, no `Password` element, and the weekday trigger at 09:50. |
| D6 | `docs/usage.md`, section "Morning digest with n8n": a part "Wake the laptop for the digest" in ASD-STE100 with a mermaid diagram: `make wake-task`, the import command, how to allow wake timers in Windows power settings, the limits (sleep only, not shut down or hibernate; plugged in; signed in), how to see the log, how to remove the task. Change 08:00 to 10:00 in the section. CHANGELOG line. |

If the laptop is already on at 09:50, the task runs the same way: it uses a running `make app` backend, or starts its own (D1).

Plugged in only (user decision, 2026-12-13): the laptop must not wake or start the digest on battery, for example in a bag during a commute, where it can overheat. The task file sets `DisallowStartIfOnBatteries` to true, and the user disables wake timers on battery. On battery days there is no digest.

Out of scope: running while signed out of Windows (needs a stored password), starting from shut down or hibernate, a "missed digest" message, any change to the workflow logic other than D3, any change to scoring.

## Decision rules (fixed before the change)
- R1. Red tests first: the new guard cases fail before the change.
- R2. Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest, including `test_no_host_paths.py`.
- R3. Reviewer, with nothing running (backend and n8n stopped), runs `WAKE_UNTIL=<now + 3 minutes> automation/wake/morning.sh`: backend health 200 within 90 s; n8n `/healthz` 200 within 60 s; the script ends at the end time; after it ends, `job-raider-api` is stopped and `job-raider-n8n` is active; the log has every step.
- R4. Reviewer, with `make app` running on port 8000, runs the same command: the script starts no second backend (no `job-raider-api` unit, nothing new on 8001), and it does not stop the `make app` backend at the end.
- R5. Reviewer: `make wake-task` writes the XML; it is well-formed; the action names the right distro and the repo path and uses the no-window method; the file is not tracked by git.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Acceptance Criteria
- [x] R1 and R2 by the coding agent, recorded in `notes.md`. (4 new cases failed first. pytest 2899 passed.)
- [x] R3, R4 and R5 by the reviewer. (2026-12-13: all pass; two small fixes in `make_task.sh`; see notes.md.)
- [x] (2026-12-13: task imported with plugged-in only; wake timers On battery Disable, Plugged in Enable; workflow at 10:00, footer off, previews off, new layout code, published as version 254300bd) W1. The user imports the task, allows wake timers when plugged in only (On battery: Disable; Plugged in: Enable), changes the Schedule Trigger in their n8n to 10:00 and turns off attribution in the 6 Telegram nodes (or imports the new workflow file), and activates the workflow.
- [x] (2026-12-13: Last Result 0; the log shows all 4 steps in 18 s; a console window showed for a moment and closed by itself, so no window stays open to close by mistake) W1b. The user runs the imported task once by hand from Task Scheduler ("Run") while at the laptop: no console window appears, and the wake log shows each step. Then the user ends it with "End" in Task Scheduler.
- [x] (2026-12-16: the user put the laptop to sleep; the log starts at 09:50:44 and the webhook answered at 10:04:51; the user received the digest at 10:06) W2. On a working day, the user puts the plugged-in laptop to sleep before 09:50 and does not touch it. The digest arrives by 10:15, and the wake log shows each step.
- [x] (replaced: digest-catch-up removed the n8n schedule; the 09:50 Windows task started the 2026-12-16 run) W3 (was n8n-digest L4). That message comes from the schedule: the n8n execution list shows a run in "trigger" mode, not "manual", at 10:00.

## Status
`applied` (2026-12-13, merged to main; live checks W1, W1b, W2 and W3 wait for the user)
