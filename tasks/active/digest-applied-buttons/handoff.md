# Handoff: "Applied" Buttons in the Telegram Digest

Read `task.md` first, then `tasks/archive/n8n-digest/task.md`. Start after `digest-catch-up` and `company-names` are on `main`. Work on the branch `task/digest-applied-buttons`. Do not make a clone or a worktree. Commit only the files that this handoff names. Never use `git add -A`.

```mermaid
flowchart LR
    A0[A0 check n8n and Telegram options] --> A1[A1 red tests]
    A1 --> A2[A2 digest buttons and sent-jobs columns]
    A2 --> A3[A3 tap workflow]
    A3 --> A4[A4 sync and filter in the digest]
    A4 --> A5[A5 docs]
    A5 --> A6[A6 checks, live test, report]
```

## Steps

1. A0, options (scratch notes in `notes.md`; no real token in any file):
   - Can the n8n Telegram node send an inline keyboard whose button count comes from an expression? If not, use an HTTP Request node with the Telegram credential (predefined credential type) for `sendMessage` with `reply_markup`.
   - Which node calls `getUpdates` and `answerCallbackQuery` with the credential (same question).
   - How the tap workflow keeps the `getUpdates` offset between runs (a small data table `job_raider_bot_state` is one way).
2. A1, tests first:
   - Extend `apps/backend-py/tests/unit/test_digest_format.py` (buttons, sent-jobs columns, applied filter).
   - New `apps/backend-py/tests/unit/test_digest_taps.py`: run the tap Code node with Node and sample `getUpdates` results (same harness style). Cases: user chat tap; other chat tap; second tap; unknown date or position; no updates; offset.
   - Extend `test_n8n_workflow.py` for the new workflow file and the new nodes.
3. A2, digest (`automation/n8n/morning-digest.json`):
   - Format digest returns the button rows (5 to a row, `Applied 1` to `Applied N`, data `ap:<sent_on>:<position>`).
   - Send digest sends the buttons. Keep HTML parse mode, no preview, no attribution.
   - Record sent jobs also writes `position`, `title`, `company`, `source_url`, and `source`.
4. A3, tap workflow (new file `automation/n8n/applied-taps.json`):
   - Schedule Trigger every 5 minutes.
   - `getUpdates` with the saved offset and `allowed_updates` `["callback_query"]`.
   - A Code node: keep taps from the settings chat id only, parse `ap:<date>:<position>`, find the row in `job_raider_sent_jobs`, and build the applied row and the answer text.
   - Insert into the data table `job_raider_applied` (`job_id`, `title`, `company`, `source_url`, `source`, `tapped_at`, `synced` false) when the job id is not there yet.
   - `answerCallbackQuery`, then a short message "Marked as applied: <title>, <company>". Save the new offset.
5. A4, sync and filter in the digest:
   - Before the shortlist is read, read `job_raider_applied`. For each row with `synced` false, POST `/api/applications/external` (header auth as the other backend calls) with `job_id`, `job_title`, `company`, `application_method` (the source label, for example "MyCareersFuture"), and `metadata.source_url`. A 2xx sets `synced` true. An error leaves it false and does not stop the digest.
   - Format digest drops the job ids in `job_raider_applied` (also not synced ones).
6. A5, docs: the section "Morning digest with n8n" in `docs/usage.md` gets a section for the tap workflow: import, credential, the two data tables, and the 24-hour limit of Telegram. STE, with a mermaid diagram.
7. A6, checks and report:
   - black, ruff, mypy gate (0 new errors), full pytest. Record the red count and the final counts.
   - R5: the reviewer runs the live test. Give the reviewer the exact steps.
   - One `CHANGELOG.md` line under Unreleased. Fill in `notes.md`; tick the criteria that passed.

## Files to commit
- `automation/n8n/morning-digest.json`, `automation/n8n/applied-taps.json`
- `apps/backend-py/tests/unit/test_digest_format.py`, `test_digest_taps.py`, `test_n8n_workflow.py`
- `docs/usage.md`, `CHANGELOG.md`
- `tasks/active/digest-applied-buttons/task.md`, `notes.md`

## Report
Give: the A0 answers, the red count, the check results, the steps for R5, and the commit hashes. Do not push.
