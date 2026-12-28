# Hand-over: Wake the Laptop for the Morning Digest

For the coding agent (Cursor or opencode). Make a new branch, `task/digest-wake`, from `main`, in the main checkout. Do not make a clone or a worktree, and do not switch away from that branch. Read `task.md` and `notes.md` in this folder first.

Rules:
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. Pass the env file to `uvicorn` by path, as `scripts/dev.sh` does; do not open it.
- Never put an API key, a bot token, a chat id, a password or a host path in a tracked file.
- Do not create, change or delete a Windows scheduled task, and do not change Windows power settings. Make the XML file only. The user imports it.
- Do not enable a systemd unit at boot, and do not turn on linger.
- Never run `scripts/mypy_gate.py --update`.

## What to build

```mermaid
flowchart TD
    MT[make wake-task] --> X[automation/wake/out/job-raider-digest.xml]
    X --> U[User imports with schtasks]
    U --> T[Windows task 09:50 Mon-Fri, wake]
    T --> S[automation/wake/morning.sh]
    S --> API[job-raider-api unit, if 8000 is free]
    S --> N8N[job-raider-n8n unit, if stopped]
    S --> L[automation/wake/logs/]
    WF[morning-digest.json: 10:00, attribution off] --> N8N
```

### D1. `automation/wake/morning.sh`
- Find the repo root from the script folder. Load nvm only where `n8n.sh` needs it (it does this itself).
- Step 1: `curl` `http://127.0.0.1:8000/api/health` with a 5 s timeout. If 200, log "backend already running" and remember that this script did not start it. Else start the unit `job-raider-api` with `systemd-run --user --unit=job-raider-api` (or a written user unit, same as `n8n.sh`), with the same `uvicorn` command and `--env-file` as `scripts/dev.sh api`, no reload, port 8000 only (do not move to another port). Wait up to 90 s for health 200.
- Step 2: if `systemctl --user is-active job-raider-n8n` is not active, run `automation/n8n/n8n.sh up`. Wait up to 60 s for `http://127.0.0.1:5678/healthz` 200.
- Step 3: sleep until `WAKE_UNTIL` (default `10:50` today, in local time). If that time has passed, do not wait.
- Step 4: if step 1 started `job-raider-api`, stop it. Leave n8n running.
- Log every step with a time stamp to `automation/wake/logs/morning-YYYY-MM-DD.log`. Keep the last 14 log files; delete older ones.
- A failed step is logged, and the script goes on. It exits 0 at the end, so Task Scheduler does not retry it.

### D2. `automation/wake/make_task.sh`
- Write `automation/wake/out/job-raider-digest.xml`, UTF-16 with a BOM if `schtasks` needs it (read Microsoft's Task Scheduler schema page and write the URL in `notes.md`).
- No visible window: the action must not open a console window while the user is signed in. Use a documented method, for example `conhost.exe --headless wsl.exe ...`. Confirm it in Microsoft's documentation, write the URL in `notes.md`, and say in the report how you tested it. If you find no documented method, stop and report.
- Values: `CalendarTrigger` with `ScheduleByWeek`, days Monday to Friday, start time 09:50; `Settings`: `WakeToRun` true, `StartWhenAvailable` false, `DisallowStartIfOnBatteries` false, `StopIfGoingOnBatteries` false, `ExecutionTimeLimit` `PT2H`, `MultipleInstancesPolicy` `IgnoreNew`; `Principal`: `LogonType` `InteractiveToken`, `RunLevel` `LeastPrivilege`, the current Windows user (from `cmd.exe /c echo %USERNAME%` or `whoami.exe` when the script runs); `Actions`: `wsl.exe` with arguments `-d <distro> -- bash -lc "<repo>/automation/wake/morning.sh"`.
- The distro is `$WSL_DISTRO_NAME`. The repo path is found when the script runs. Neither is in a tracked file.
- Print the import command for the user, in its own line:

```text
schtasks /Create /TN "Job Raider morning digest" /XML "<path to the XML>"
```

- Also print the command to remove it (`schtasks /Delete /TN "Job Raider morning digest"`).

### D3. Workflow file
- `Weekday 08:00` becomes 10:00, Monday to Friday. Rename the node to `Weekday 10:00`, and change every reference to the old name.
- In the 6 Telegram nodes, turn off "Append n8n Attribution" (the option name in the node's additional fields). Read the option name from the n8n 2.50.9 node; do not guess it.
- Import the changed file into the native n8n with `n8n import:workflow` to prove it imports. Then delete that imported copy, so the user's own linked workflow stays the only active candidate. Do not change or delete the user's workflow, its credentials, or the data table.

### D4. Makefile and `.gitignore`
- `make wake-task` runs `bash automation/wake/make_task.sh`. Add it to `make help`.
- `.gitignore`: `automation/wake/out/` and `automation/wake/logs/`.

### D5. Guard tests
Write them first (red). Cases in `task.md`, part D5. The XML test runs `make_task.sh` with the output folder set to a pytest `tmp_path` (add an `--out` argument or a `WAKE_OUT_DIR` setting), and with `whoami.exe` absent it uses a placeholder user name.

### D6. Documentation
In `docs/usage.md`, section "Morning digest with n8n": change 08:00 to 10:00, and add "Wake the laptop for the digest" (contents in `task.md`, part D6), in ASD-STE100 with a mermaid diagram. Each command is in its own code block, with a label before it. Add a CHANGELOG line under Unreleased.

## Checks before the report

From `apps/backend-py`, one at a time.

Format check:

```bash
.venv/bin/python -m black --check main.py scripts/ src/ tests/
```

Lint check:

```bash
.venv/bin/python -m ruff check main.py scripts/ src/ tests/
```

Type gate (never add `--update`):

```bash
.venv/bin/python scripts/mypy_gate.py
```

Full tests:

```bash
.venv/bin/python -m pytest -q
```

From the repository root, a short run of the wake script (stop the backend and n8n first):

```bash
WAKE_UNTIL="$(date -d '+3 minutes' +%H:%M)" bash automation/wake/morning.sh
```

Make the task file:

```bash
make wake-task
```

## Report
Write a review section in `notes.md`: the changed files, the red and green test counts, the check results, the short-run log, the Microsoft and n8n doc URLs that you used, and anything from D1 to D6 that you could not do. Tick the criteria that you did in `task.md`. Do not commit, merge or push. Leave n8n running as you found it.
