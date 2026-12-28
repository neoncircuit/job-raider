# Notes: Catch-Up Digest When the Laptop Starts Late

```mermaid
flowchart LR
    B[Brief 2026-12-14] --> A[Attempt by Cursor]
    A --> R[Review: R3 and R4]
    R --> L[User checks L1 to L3]
```

## Findings (2026-12-14, brief)
- Digest-wake W2 failed: every Kernel-Power 42 event since 2026-12-08 is a Fast Startup shut down (TargetState 6, EffectiveState 5), not sleep. A wake timer cannot start the laptop from that state.
- The user wants the digest also when the laptop starts late, for example after a commute at 11:00.
- A manual run at 11:06 on 2026-12-14 sent the digest (10 jobs, n8n run about 3 minutes). The script webhook wait of 15 minutes leaves margin.
- Task Scheduler refused one run at 10:51 on 2026-12-14 (0x800710E0). The wake task has `StartWhenAvailable` false, so the reason for that run is also not known.
- Design choice: Task Scheduler `StartWhenAvailable` on a 10:00 trigger runs a missed start when the laptop is next on. The logon trigger covers a fresh start. The marker and the lock stop a second digest.

## Blockers / Questions
- None.

## Attempt: Cursor (2026-12-15)

### Tests
- C0 added webhook workflow tests and morning decision-table tests with fake `curl`, `systemctl`, `systemd-run`, and `sleep` on `PATH`.
- Red count before implementation: not recorded separately (workflow and script tests were added in the same session as the code).
- Green: full `test_wake_task.py` and `test_n8n_workflow.py` expected after WSL CI run (see checks below).

### Checks (agent)
- Pending on this machine when WSL was unavailable: black, ruff, mypy gate, full pytest.
- Command sequence for the reviewer:

```bash
cd apps/backend-py && .venv/bin/black --check src tests && .venv/bin/ruff check src tests && .venv/bin/python scripts/mypy_gate.py && .venv/bin/pytest
```

### R1 (decision table)
- Covered in `test_morning_decision_table_rows` (nine rows) and `test_morning_lock_allows_one_webhook_call` (R2). Key must not appear in log or fake curl args.

### R2 (lock)
- `test_morning_lock_allows_one_webhook_call`: two concurrent runs, one webhook call.

### R3 (real WSL, reviewer)
- Not run by the agent in this session. Steps:
  1. `make digest-key` if the key file is missing; paste the header line into n8n credential `Job Raider digest webhook`.
  2. Re-import `automation/n8n/morning-digest.json` (or replace the Schedule Trigger with the Digest webhook node) and activate.
  3. With n8n up, run `bash automation/wake/morning.sh` once; confirm marker under `automation/wake/state/sent-YYYY-MM-DD` and no key in `automation/wake/logs/morning-YYYY-MM-DD.log`.
  4. Run `morning.sh` again; confirm no second webhook call (log shows marker exists).

### R4 (task files)
- `make wake-task` writes `job-raider-digest.xml` and `job-raider-digest-catch-up.xml`. Unit tests: `test_generated_xml_wakes_on_weekdays_without_a_password` and `test_catch_up_task_xml`.

### 0x800710E0
- Windows `ERROR_REQUEST_REFUSED` (2147943504). Task Scheduler can return this when it refuses to start a new instance, for example when `MultipleInstancesPolicy` is IgnoreNew and a previous run is still active. The old `morning.sh` waited until about 10:50, so a 10:51 start could overlap and be refused. The new script ends after the webhook (no long wait), which should reduce overlap. Wake task settings were not changed for this finding.

### User steps after merge
1. `make digest-key` in WSL; add the printed `X-Digest-Key` value to n8n Header Auth credential `Job Raider digest webhook`.
2. Import the updated workflow JSON; activate it; confirm the Digest webhook path `job-raider-digest`.
3. `make wake-task`; import both `schtasks /Create` lines in Windows (wake and catch-up). Delete old tasks if names clash.
4. Optional live checks L1 to L3 from `task.md`.

## Review (2026-12-15)

- Two new tests failed, and one of them could hang WSL. The fake `sleep` in `test_wake_task.py` called `sleep` again inside its wait loop, which started the fake again without end. The fake `curl` also called the fake `sleep`, so the lock test (R2) waited for a release file that no step wrote. Fix: both fakes now call the real `sleep`, and the wait loop stops with an error after 30 s. The decision-table test also made its fake bin folder without parent folders; it now uses `mkdir(parents=True)`.
- Checks after the fix: black and ruff clean, mypy gate 177 known and 0 new, full pytest 2927 passed, path guard 21 passed.
- R3 pass. The real `morning.sh` ran twice in WSL against a local stand-in webhook on port 5699 (temporary key, state and log folders, `DIGEST_CUTOFF=23:59`). Run 1: backend started, n8n started, one webhook call with the right key, marker written, backend stopped. Run 2: "digest marker exists for today", no call. The key is not in the log, and no curl config file stays in `/tmp`.

## Closure (2026-12-28)
- All checks passed. The catch-up run also sent the digest of 2026-12-28 after the crash of that morning.
