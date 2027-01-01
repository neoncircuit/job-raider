# Handoff: "Applied" Buttons in the Telegram Digest

Read `task.md` first. It has the design, the constraints and the pass rules. Work on the branch `task/digest-applied-buttons`, made from `main`. Do not make a clone or a worktree. Never use `git add -A`, `git stash` or `git reset`. Do not push.

The morning run uses the files of this checkout. Do not leave a broken `morning.sh` in the checkout between 09:45 and 10:30 on a weekday. Before that time, commit your work and switch to `main`.

```mermaid
flowchart LR
    S1[1 Red tests] --> S2[2 Part A: program]
    S2 --> S3[3 Part B: morning script]
    S3 --> S4[4 Part C: service and token]
    S4 --> S5[5 Docs]
    S5 --> S6[6 Checks and report]
    S6 --> S7[Reviewer: R7 live test]
```

## Steps
1. Tests first:
   - New `apps/backend-py/tests/unit/test_telegram_taps.py` for R1, R2, R3 and R5. Use a local HTTP server in place of Telegram and the backend. Make the Telegram base address a parameter.
   - Build the sample message with the real "Format digest" and "Add company links" code (see `test_digest_format.py` and `test_digest_company_links.py`), and change the HTML to text and entities in the test. If the digest format changes later, the test then fails.
   - Extend `test_wake_task.py` for R4.
2. Part A. Keep the functions that read a message, change the state and call HTTP separate. Import backend code only in `sync`, so the listener stays small.
3. Part B. Change only the webhook function and the main function of `morning.sh`. Keep the 404 retry, the marker rules and exit code 0.
4. Part C. Keep the token out of the command line and out of the service file.
5. Docs: a new section "Mark a digest job as applied" in `docs/usage.md`, and one line in `CHANGELOG.md` under Unreleased. ASD-STE100, no emojis, each command in its own snippet with its label before it.
6. Run black, ruff, the mypy gate and the full pytest. Then write the report.

## Do not do these
- Do not send a message with the real bot, call the digest webhook, or start the morning script without the test settings. Each one can send a real message to the user.
- Do not ask for the token, and do not look for it in n8n.
- Do not start the service. The user does that in R7.

## Files to commit
- `automation/wake/telegram_taps.py`, `automation/wake/taps.sh`, `automation/wake/morning.sh`, `Makefile`
- `apps/backend-py/tests/unit/test_telegram_taps.py`, `apps/backend-py/tests/unit/test_wake_task.py`
- `docs/usage.md`, `CHANGELOG.md`
- `tasks/active/digest-applied-buttons/task.md`, `tasks/active/digest-applied-buttons/notes.md`

## Report
Give: the number of failed tests before the change, the check results, the memory number of R6, each pass rule with its result, all differences from the design with the reason, and the commit hashes.
