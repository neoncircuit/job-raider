# Notes: Wake the Laptop for the Morning Digest

## Why this task (2026-12-13)

```mermaid
flowchart TD
    Q[Digest at a fixed time] --> A{Laptop awake?}
    A -- no --> F1[No message]
    A -- yes --> B{WSL, n8n and backend running?}
    B -- no --> F2[No message, or 'backend not running']
    B -- yes --> OK[Digest arrives]
```

After checks L1 to L3 of n8n-digest, the user asked how the digest can run when they are asleep. Without help, the user must leave the laptop awake with `make app` open in a terminal. WSL stops a short time after its last terminal closes, and the n8n service does not start at boot.

Options that were looked at:
- A Windows scheduled task that wakes the laptop and starts the services (chosen by the user).
- Run the digest when the user starts the app (no fixed time). Not chosen: the user wants the list at a fixed time.
- `make dev` and `make app` start n8n. Not needed with the chosen option: the wake script starts n8n and the backend itself.

The user moved the digest from 08:00 to 10:00.

## Facts (2026-12-13)
- WSL 3.0.5, distro `ubuntu` with systemd on. Ollama starts with WSL.
- `scripts/dev.sh api` runs `uvicorn src.api.main:app --host 127.0.0.1 --port <port> --env-file apps/backend-py/.env`, with reload in dev mode. If port 8000 is busy, it moves to the next free port.
- The n8n service is `job-raider-n8n`. `automation/n8n/n8n.sh up` writes and starts it. It is not enabled at boot, and linger is off.
- n8n run times: two full runs took 3 minutes and 2 minutes. The workflow polls for up to 45 minutes, so the wait window ends at 10:50.
- The Windows wake-timer setting was not read (the `powercfg` query gave no output from WSL). The user checks it in W1.

## Attempted Approaches
- None before 2026-12-13.

## Laptop already on (2026-12-13)
The user asked what happens if the laptop is on at 09:50. The task runs the same way. A task with `InteractiveToken` that runs `wsl.exe` opens a console window, which would stay open until 10:50; if the user closes it, the script stops. The brief now requires no visible window (D2, R5, W1b).

## Review (2026-12-13)

Branch `task/digest-wake`, from `main`. Not committed, not merged, and not pushed. n8n was active at the start and is active at the end. The backend unit `job-raider-api` is not running.

```mermaid
flowchart LR
    T[make wake-task] --> X[UTF-16 task file, not tracked]
    S[morning.sh] --> A[Start backend if port 8000 is down]
    A --> N[Start n8n if the unit is stopped]
    N --> W[Wait until WAKE_UNTIL]
    W --> Z[Stop the backend only if this script started it]
```

### Changed files

- `automation/wake/morning.sh`
- `automation/wake/make_task.sh`
- `automation/n8n/morning-digest.json`
- `apps/backend-py/tests/unit/test_wake_task.py`
- `Makefile`
- `.gitignore`
- `docs/usage.md`
- `CHANGELOG.md`

`automation/wake/out/` and `automation/wake/logs/` are ignored. The task file and the short-run log are not tracked.

### Tests

Red first: 4 failed. The schedule was still 08:00, attribution was unset, and the wake scripts did not exist.

Green after the change: `test_wake_task.py` 4 passed.

### Checks

| Check | Result |
|---|---|
| black --check | pass |
| ruff | pass |
| mypy gate | 0 new errors (177 known; baseline not updated) |
| pytest | 2899 passed |
| short run | exit 0. See the log below |
| make wake-task | wrote the XML, UTF-16 with a BOM |

Short run, with the backend and n8n stopped first. `WAKE_UNTIL` was 3 minutes ahead.

| Step | Log |
|---|---|
| Backend at start | health 000 |
| `job-raider-api` | started, health 200 at 15 s |
| n8n | was inactive, health 200 at 8 s |
| Wait | until the end time, then finished |
| After | `job-raider-api` stopped, `job-raider-n8n` active |

The n8n unit is `static` (not enabled). Linger is off. The API unit is a transient unit and is gone after the stop.

### Import

`n8n import:workflow` on n8n 2.50.9 imported 1 workflow with no error. That copy was deleted. The two workflows that were already on this machine are still there. Their ids did not change. Credentials and the data table were not changed.

### Documentation used

Task Scheduler schema, including `WakeToRun`, `CalendarTrigger`, and `ScheduleByWeek`:

```text
https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-schema
```

`WakeToRun` element:

```text
https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-waketorun-settingstype-element
```

The task file is UTF-16 little-endian with a BOM. `schtasks /Create /XML` reads that encoding. The schema page defines the elements. It does not state the file encoding.

No visible window: `conhost.exe --headless` is not a documented command. The Windows Terminal maintainers say those `conhost` arguments are an unsupported implementation detail:

```text
https://github.com/microsoft/terminal/issues/2010
```

The action uses `powershell.exe` with `-WindowStyle Hidden`. That switch is documented here:

```text
https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_powershell_exe
```

Test of that switch: a new `powershell.exe` process was started with `-NoProfile -NonInteractive -WindowStyle Hidden`. After 1 second its main window handle was 0. An earlier start from this console also had no visible window for that process. This does not register a Windows task. Check W1b is the test while the user is signed in.

n8n 2.50.9 Telegram node, additional field display name `Append n8n Attribution`, property `appendAttribution`. The installed node defaults it to true when the property is absent and the node version is 1.1 or later, so the workflow sets it to false. The workflow file has 5 Telegram nodes, not 6. Attribution is off on all 5.

### D1 to D6

D1 to D6 are done. R3, R4, and R5 are for the reviewer.

## Reviewer results (2026-12-13)

```mermaid
flowchart LR
    R3[R3: nothing running] --> A[backend 200 in 10 s, n8n 200 in 8 s, backend stopped at end, n8n active]
    R4[R4: backend already on 8000] --> B[no second backend, backend left running]
    R5[R5: make wake-task] --> C[XML well-formed, hidden window, not tracked]
```

The reviewer ran the backend checks again on the branch: black and ruff pass, mypy gate 177 known and 0 new, pytest 2899 passed.

| Rule | Result | Pass |
|---|---|---|
| R3 nothing running | backend health 200 10 s after start; n8n health 200 8 s after its start; the script ended at the end time (135 s run, exit 0); after the end, `job-raider-api` inactive and `job-raider-n8n` active; the log has every step | yes |
| R4 backend already on port 8000 | log "backend already running"; no `job-raider-api` unit; nothing on 8001; the running backend still answered 200 after the script ended | yes |
| R5 task file | UTF-16 with a BOM; well-formed; `WakeToRun` true; `InteractiveToken`; no `Password` element; Monday to Friday at 09:50; `powershell.exe -WindowStyle Hidden` runs `wsl.exe -d <distro>` with the repo path; the file is ignored by git | yes |

Fixes made by the reviewer (small, found in review):
- `make_task.sh` printed the import command with a Linux path. `schtasks.exe` is a Windows program and cannot open that path. The script now prints the Windows path from `wslpath -w`.
- `make_task.sh` ran `whoami.exe` with the caller's input. `whoami.exe` read that input. When the reviewer fed a check script to bash on standard input, the rest of the script was lost. `whoami.exe` now gets no input (`</dev/null`).
- `.gitignore` had Windows line ends (CRLF) after the edit. It is LF again, as on `main`.
- After the fixes: the wake, workflow and path-guard tests passed (35).

Other points:
- The workflow has 5 Telegram nodes, not 6 as the brief said. All 5 have attribution off.
- `-WindowStyle Hidden` can show a console window for a very short time before PowerShell hides it. Check W1b shows what the user sees.
- The reviewer started a stand-in backend for R4 and stopped it after the check. n8n is active, as it was before the checks.

## Plugged in only (2026-12-13)
The user carries the laptop in a bag during a commute. A wake on battery can make it overheat. Decision: the digest runs only when plugged in.
- `make_task.sh`: `DisallowStartIfOnBatteries` is now true. `StopIfGoingOnBatteries` stays false: if the user unplugs an awake laptop during a run, the run ends normally, and `morning.sh` still stops the backend that it started.
- Windows power setting "Allow wake timers": On battery Disable, Plugged in Enable. The user sets this in W1.
- The guard test checks `DisallowStartIfOnBatteries` true. It failed before the change (red) and passes after it.
- The user imports the task again after `make wake-task`.

## Live checks (2026-12-13)
- W1: the task is imported again with `DisallowStartIfOnBatteries` true (read back with `schtasks /Query /XML`). Wake timers: On battery Disable, Plugged in Enable (read with `powercfg /q`). The first value for Plugged in was "Important Wake Timers Only", which does not wake for this task; the user changed it to Enable. The n8n workflow is at 10:00, footer off in the 5 Telegram nodes, previews off in `Send digest`, the new layout code (same as the repo file), published as version 254300bd.
- W1b: Run by hand at 15:53. Task Scheduler Last Result 0. Log: backend not running, so the script started `job-raider-api` (health 200 after 18 s); n8n already active; end time 10:50 had passed, so no wait; the script stopped `job-raider-api`. The user saw a console window for a moment, and it closed by itself. The `-WindowStyle Hidden` method hides the window after PowerShell starts. Result: no window stays open, so the user cannot close it by mistake. The criterion text says "no console window appears"; the short flash is recorded here, and the user accepted it.

## Live check W2 (2026-12-14): fail
- No digest. No wake log for 2026-12-14. Task Scheduler: no run at 09:50; one run at 10:51 after the user started the laptop, Last Result -2147020576 (0x800710E0, the request was refused).
- Windows System log: one low-power period from 01:25 to 10:45 with no wake between. Kernel-Power 42 at 01:25 has TargetState 6 (shut down) and EffectiveState 5 (hibernate): a Fast Startup shut down, not sleep. Every Kernel-Power 42 event since 2026-12-08 has the same values, so the laptop is shut down, not put to sleep, each time.
- Cause: a wake timer wakes a computer from sleep (S3) only. It cannot start a computer that is shut down or in hibernate. The settings were correct: RTC wake plugged in Enable, WakeToRun true, trigger Mon to Fri 09:50, no group policy for wake timers, the laptop on AC power.
- The design assumes that the user puts the laptop to sleep. W2 and W3 wait for a night where the laptop sleeps (Start, Power, Sleep) while plugged in.

## Live check W2 again (2026-12-15): fail
- No digest. No wake log for 2026-12-15. Task Scheduler: no run today; Last Run is still 2026-12-14 10:51.
- Windows System log: one low-power period from 01:18 to 10:04 with no wake between (Power-Troubleshooter: no wake source). Kernel-Power 42 at 01:18 has TargetState 6 (shut down) and EffectiveState 5 (hibernate) again, with Kernel-Power 187 (a user-mode process called SetSuspendState or SetSystemPowerState). The event text says "entering sleep", but the state values show a Fast Startup shut down.
- Power actions (read with `powercfg /qh`): lid Sleep, power button Sleep, sleep button Sleep, Start menu power button Sleep. Standby (S3) is available (`powercfg /a`). So these actions do not explain the shut down; the user is asked how the laptop was put down that night.
- The user started the laptop at 10:06. The reviewer started the backend and n8n at 10:29, and the user ran the workflow by hand: 9 jobs, each with its source label.

## Blockers / Questions
- None.

## Closure (2026-12-28)
- All checks passed. Known limit: on 2026-12-28 Windows crashed about 3 minutes after the wake (bug check 0x9F, a driver power problem; the driver is not identified). The user now keeps the laptop awake and locked at night.
