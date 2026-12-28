# Task: Catch-Up Digest When the Laptop Starts Late

## Goal
On a working day, the user gets the morning digest once, also when the laptop is off, asleep, or on battery at 10:00. When the user starts or wakes the laptop later that day (before the cut-off time), the digest runs then. The script starts the digest; n8n no longer has its own timer.

## Problem
- Live check W2 of `tasks/archive/digest-wake/` failed on 2026-12-14: the laptop was shut down (Fast Startup), and a wake timer cannot start a laptop that is shut down. The user started the laptop at 10:45 and got no digest.
- The n8n Schedule Trigger fires at 10:00 only. n8n does not run a missed schedule later.
- The wake task does not start on battery (`DisallowStartIfOnBatteries`, the bag rule). If the user uses the laptop on battery at 09:50, there is no digest.
- On 2026-12-14 at 10:51, Task Scheduler tried the wake task once after the start and refused it (Last Result 0x800710E0). The cause is not known.

```mermaid
flowchart TD
    A["Task 'wake': 09:50 Mon-Fri, wakes the laptop, plugged in only"] --> M[morning.sh]
    B["Task 'catch-up': 10:00 Mon-Fri, run late if missed, at sign-in; any power, no wake"] --> M
    M --> L{Another copy running?}
    L -- yes --> X[Exit]
    L -- no --> D{"Weekday, before 18:00, and no sent marker for today?"}
    D -- no --> X
    D -- yes --> T{Before 10:00?}
    T -- yes --> W[Wait until 10:00]
    T -- no --> U[Start backend and n8n if needed]
    W --> U
    U --> H[POST to the n8n digest webhook, wait for the end of the run]
    H -- "2xx" --> K[Write the sent marker for today]
    H -- error --> E[Log it, no marker; the next start tries again]
    K --> S[Stop the backend if this script started it]
    E --> S
```

## Plan
The steps are in `handoff.md` (C0 to C5).

## Constraints & Context
- One schedule: the n8n workflow loses its Schedule Trigger and gets a Webhook trigger. The time 10:00 and the cut-off 18:00 are named settings of the script (environment values with defaults). This is the first half of the Next Up item "Digest schedule setting in the app".
- The webhook listens on n8n only (127.0.0.1:5678; n8n does not listen on other addresses). It needs a header key. The key is in a file outside the repository, readable by the user only. The key never goes into the repository, a log, or the task XML.
- The wake task keeps its rules: 09:50, `WakeToRun`, `DisallowStartIfOnBatteries` true. The catch-up task never wakes the laptop.
- The script still exits 0 and logs each step. Never two digests on one day; a failed run writes no marker.
- Do not create or change Windows tasks or power settings. `make wake-task` writes the task files; the user imports them.
- Keep dry run as the default (the workflow already sends `"dry_run": true`). Do not make LinkedIn auto-submit reachable.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. Never print a token, key, or chat id.
- Never run `scripts/mypy_gate.py --update`. No full host paths in tracked files.

## Acceptance Criteria
- [x] Tests first (cases in `handoff.md`); record the red count.
- [x] (2026-12-15, after the review fix: 2927 passed) Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest.
- [x] R1. Decision table: each row of the table in `handoff.md` gives the expected action, with a fake clock, a fake `curl`, and a fake `systemctl` (no real backend, n8n, or network).
- [x] R2. Lock: two copies that start at the same time make one webhook call.
- [x] R3. Real run in WSL, reviewer: with n8n running and a stand-in webhook workflow, the script calls the webhook once, writes the marker, and a second run makes no call. The key does not appear in the log.
- [x] R4. Task files: `make wake-task` writes two well-formed UTF-16 task files. Wake: as today. Catch-up: Mon to Fri 10:00 with `StartWhenAvailable` true, a logon trigger for the current user, `WakeToRun` false, `DisallowStartIfOnBatteries` false, `InteractiveToken`, no password.
- [x] (2026-12-28: sign-in at about 11:16, digest at 11:22; 2026-12-21: sign-ins at 11:47 and 19:31 found the marker and sent nothing) L1 (user). Laptop shut down or asleep at 10:00; the user starts it before 18:00 and signs in; the digest arrives within 10 minutes. A second sign-in that day sends nothing.
- [x] (2026-12-16) L2 (user). Digest-wake W2 again: laptop asleep and plugged in; the digest arrives once, about 10:00.
- [x] (2026-12-26: "weekend; no digest") L3 (user). A Saturday sign-in sends nothing.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Status
`ready` (brief written 2026-12-14, for Cursor or opencode)
