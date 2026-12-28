# Task: "Applied" Buttons in the Telegram Digest

## Goal
The user marks a digest job as applied with one tap in Telegram. n8n records the tap, replies with a confirmation, and at the next digest run tells Job Raider ("applied elsewhere"). After that, the job is not in the digest or the app shortlist again.

## Problem
- On 2026-12-15 the digest showed an Alphaeus role that the user applied for on MyCareersFuture the day before. The digest drops only jobs that Job Raider knows as applied (`AppliedGuard`: applications in the app, "I applied elsewhere", the LinkedIn applied list). An application on MyCareersFuture is not known to the app, and the app cannot read the user's MyCareersFuture account.
- The user reads the digest on the phone, often away from the laptop. Marking a job in the app needs the laptop and a running backend.
- Telegram sends button taps to a public HTTPS address (webhook), or keeps them for a bot to fetch with `getUpdates`. n8n runs on the laptop with no public address, so the design uses `getUpdates`. Telegram keeps an update for 24 hours only.

```mermaid
sequenceDiagram
    participant D as Digest workflow
    participant T as Telegram
    participant U as User (phone)
    participant P as Tap workflow (every 5 min)
    participant B as Job Raider API
    D->>T: Digest message with buttons "Applied 1" to "Applied N"
    U->>T: Taps "Applied 2"
    P->>T: getUpdates (callback_query, saved offset)
    T-->>P: Tap: date and position
    P->>P: Chat id is the user's? Find the job in the sent-jobs table
    P->>P: Add a row to the applied table (not synced)
    P->>T: answerCallbackQuery and "Marked as applied: title, company"
    Note over D,B: Next digest run (backend is up)
    D->>B: POST /api/applications/external for each row that is not synced
    D->>D: Mark the rows synced; drop applied jobs from the digest
```

## Plan
The steps are in `handoff.md` (A0 to A6).

## Constraints & Context
- Do this task after `tasks/archive/digest-catch-up/` and `tasks/archive/company-names/`. All three change `automation/n8n/morning-digest.json`. Start from `main` after both are merged.
- Accept a tap only from the chat id in the workflow settings. Ignore other chats and log nothing that has the chat id.
- The button data is short (Telegram allows 64 bytes): the digest date and the job position, for example `ap:2026-12-15:2`. The sent-jobs table gets the columns that the tap workflow needs (position, title, company, listing URL, source).
- A second tap on the same job adds no second row and gives the same confirmation.
- The bot token and the chat id never go into a repository file, a log, or a test fixture. Use n8n credentials and the existing settings pattern.
- If the Telegram node cannot send a button list whose length changes with the job count, use an HTTP Request node with the Telegram credential. Do not put the token in a URL in the file.
- Nothing calls Telegram `setWebhook`. A webhook on the bot stops `getUpdates`.
- The digest still works when the applied table is empty, when the backend call fails (the rows stay not synced and are sent again next run), and when Telegram returns no updates.
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. Never print a token, key, or chat id.
- Never run `scripts/mypy_gate.py --update`. No full host paths in tracked files.

## Acceptance Criteria
- [ ] Tests first (cases in `handoff.md`); record the red count.
- [ ] Backend checks pass: black, ruff, mypy gate (0 new errors), full pytest.
- [ ] R1. Buttons: for N jobs the digest has N buttons "Applied 1" to "Applied N" (5 to a row) with the data `ap:<date>:<position>`; with no new jobs, no buttons.
- [ ] R2. Tap handling (Code node run with Node, as in `test_digest_format.py`): a tap from the user chat gives one applied row and a confirmation text; a tap from another chat gives nothing; a second tap gives no new row; a tap for an unknown date or position gives a "not found" answer and no row; the next offset is the last update id plus 1.
- [ ] R3. Sync and filter: unsynced rows give one POST each with `job_id`, `job_title`, `company`, `application_method` (the source label), and the listing URL in `metadata.source_url`; a 2xx marks the row synced; an error leaves it not synced; applied job ids are not in the digest.
- [ ] R4. Workflow files: `test_n8n_workflow.py` checks both workflow files (no token, no chat id, no `setWebhook`, credential references only).
- [ ] R5. Live, reviewer: with n8n running, a test message with one button from the bot, the user taps it, and the tap workflow (run by hand) records one row and sends the confirmation.
- [ ] L1 (user). The user taps "Applied" on a real digest job; the confirmation comes within 10 minutes; the next digest does not show the job, and the Applications page shows it as applied elsewhere.
- If a rule fails, report the numbers and stop; do not tune after the run.

## Status
`ready` (brief written 2026-12-15, for Cursor or opencode; starts after digest-catch-up and company-names)
