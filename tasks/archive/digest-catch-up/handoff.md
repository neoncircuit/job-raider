# Handoff: Catch-Up Digest When the Laptop Starts Late

Read `task.md` first, then `tasks/archive/digest-wake/task.md` and its `notes.md` (W2 failure). Work on the branch `task/digest-catch-up`. Do not make a clone or a worktree. Commit only the files that this handoff names. Never use `git add -A`.

```mermaid
flowchart LR
    C0[C0 red tests] --> C1[C1 workflow webhook]
    C1 --> C2[C2 key file]
    C2 --> C3[C3 morning.sh]
    C3 --> C4[C4 two task files]
    C4 --> C5[C5 docs, checks, report]
```

## Steps

1. C0, tests first. Extend `apps/backend-py/tests/unit/test_wake_task.py` and `test_n8n_workflow.py`. Run the script tests with stand-ins on `PATH` (fake `curl`, `systemctl`, `systemd-run`, `date` or a clock override such as `DIGEST_NOW`) and a temporary state folder. No real network or services in unit tests.
2. C1, `automation/n8n/morning-digest.json`:
   - Replace the node "Weekday 10:00" (Schedule Trigger) with a Webhook node "Digest webhook": method POST, path `job-raider-digest`, authentication Header Auth with a credential reference (no value in the file), response mode "When Last Node Finishes".
   - Connect it to "Settings" as the old trigger was. Do not change other nodes.
   - Update `test_n8n_workflow.py`: no Schedule Trigger, one Webhook trigger with the path and Header Auth, and the existing secret checks still pass.
3. C2, key file:
   - `make digest-key` (or a step of `make wake-task`) makes a random key in the file `digest-webhook-key` in `${XDG_CONFIG_HOME:-$HOME/.config}/job-raider/`, mode 600, when the file does not exist. It never replaces an existing key.
   - It prints the key once to the terminal with the header name, so the user can put it in the n8n Header Auth credential. It writes the key to no other file.
4. C3, `automation/wake/morning.sh` (keep the current step style, the log, and exit 0):
   - Lock with `flock` on a file in a state folder (`automation/wake/state/`, add it to `.gitignore`). A second copy exits at once.
   - Decision, in this order (named constants with defaults: `DIGEST_AT` 10:00, `DIGEST_CUTOFF` 18:00):
     1. Saturday or Sunday: exit.
     2. A marker `sent-YYYY-MM-DD` for today exists: exit.
     3. Now at or after `DIGEST_CUTOFF`: exit.
     4. Now before `DIGEST_AT`: wait until `DIGEST_AT`, then check the marker again.
   - Start the backend and n8n as today (only when health is not 200).
   - POST to `http://127.0.0.1:5678/webhook/job-raider-digest` with the key header; read the key from the file and do not put it on the command line of a process that other users can see (use a curl config on stdin or a header file). Timeout 15 minutes.
   - A 2xx answer: write the marker. Any other result: log the HTTP code only, write no marker.
   - Stop the backend if this script started it. Remove the old wait until `WAKE_UNTIL` and its setting.
   - Keep markers and logs for 14 days.
5. C4, `automation/wake/make_task.sh`:
   - Write two files to `automation/wake/out/`: the wake task (as today) and a new catch-up task "Job Raider digest catch-up" (rules in `task.md`, R4). Both run the same hidden PowerShell and `wsl.exe` command.
   - Use `MultipleInstancesPolicy` IgnoreNew in both. Print both import commands with Windows paths.
   - Find what the 0x800710E0 refusal of 2026-12-14 10:51 means for a task with `InteractiveToken` and `DisallowStartIfOnBatteries`, and record it in `notes.md`. Change the task settings only if the cause is in them.
6. C5, documentation and checks:
   - `docs/usage.md`: the digest section and its diagram (one schedule, the catch-up, the key, the cut-off, how to change the two times).
   - CHANGELOG line under Unreleased.
   - `tasks/archive/digest-wake/notes.md` is not yours to change.
   - Checks: black, ruff, mypy gate (never `--update`), full pytest. R3 and R4 results in `notes.md`.

## Decision table (R1)

"Now" is local time. "Marker" means `sent-<today>` exists.

| Day | Now | Marker | Webhook result | Expected |
|---|---|---|---|---|
| Mon | 10:45 | no | 200 | one call, marker written |
| Mon | 10:45 | yes | - | no call, no service start |
| Mon | 18:30 | no | - | no call, no service start |
| Sat | 11:00 | no | - | no call, no service start |
| Mon | 09:50 | no | 200 | waits until 10:00, one call, marker written |
| Mon | 09:50 | marker written during the wait | - | no call |
| Mon | 10:45 | no | 500 | one call, no marker, log has the code |
| Mon | 10:45 | no | timeout | one call, no marker |
| Mon | 10:45, backend already up | no | 200 | backend not started and not stopped |

Also test: the key does not appear in the log or in the arguments of the fake `curl`; the script exits 0 in every row.

## Report

Write the results in `tasks/archive/digest-catch-up/notes.md`, under a section named for the attempt: red and green counts, checks, R1 to R4, the 0x800710E0 finding, and the steps the user must do (new key in n8n, replace the trigger in their n8n copy, import both task files). If a rule of `task.md` fails, report the numbers and stop; do not tune after the run.
