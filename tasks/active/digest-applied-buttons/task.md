# Task: "Applied" Buttons in the Telegram Digest

## Goal
The user marks a digest job as applied with one tap in Telegram. The button shows that the tap is recorded. Before the next digest run, Job Raider gets the application as "applied elsewhere".

## Problem
- Job Raider does not know about an application that the user makes on a different site. The user must mark it in the app, on the laptop, with the backend running. The user usually reads the digest on the phone.
- On 2026-12-15 the digest showed an Alphaeus role that the user applied for on MyCareersFuture the day before.

### What changed after the first plan (2026-12-15)
- Since 2026-12-28 the digest does not send the same company and title again for 30 days. So most repeats are already stopped without this task.
- The value that stays: the Applications page shows applications made from the phone, and a repost after more than 30 days stays out of the digest.

### Why the first plan cannot work (checked with n8n 2.50.20 on 2027-01-01)
- No n8n node reads button taps with `getUpdates`. The Telegram credential works only in the Telegram nodes. The general credentials of the HTTP Request node change the headers, the body and the query, but Telegram needs the token in the URL path. The token would be visible in the workflow.
- The Telegram Trigger node needs a public HTTPS address.
- The Telegram node cannot send a button list that changes with the number of jobs. Four forms were tested with a false token and a local server: three sent no buttons, and one sent buttons without text. See `notes.md`.

## Design
n8n and its workflow do not change. A small Python program outside n8n adds the buttons and reads the taps.

```mermaid
sequenceDiagram
    participant M as morning.sh
    participant N as n8n
    participant T as Telegram
    participant L as Tap listener (user service)
    participant U as User (phone)
    participant B as Job Raider API
    M->>B: Sync: POST each tap that is not sent yet
    M->>N: Call the digest webhook
    N->>T: Send the digest (no change)
    N-->>M: Reply with the sent message
    M->>T: Attach the buttons to that message
    U->>T: Tap "Applied 2"
    L->>T: getUpdates (waits for a tap)
    T-->>L: The tap, with the digest message
    L->>L: Read the title, company and link of job 2, then save
    L->>T: Short answer, and the button becomes "Undo 2"
```

### Part A: program `automation/wake/telegram_taps.py`
It runs with the Python of the backend `.venv`. It has three commands.

1. `attach`: reads the webhook reply from a file, counts the numbered jobs in the message, and calls `editMessageReplyMarkup`. The buttons are "Applied 1" to "Applied N", 5 to a row, with the data `ap:<number>`. It also saves the chat id of the message as the permitted chat. A reply without numbered jobs gets no buttons.
2. `listen`: calls `getUpdates` with a 50-second wait and `allowed_updates` `["callback_query"]`. Thus, the answer comes in seconds. Telegram refuses an answer that comes too late, so a run every 5 minutes is not sufficient.
   - It accepts a tap only from the permitted chat.
   - It reads the job from the message in the tap: the numbered bold line is the title, the next line is the company, and the first link of the block is the listing URL. Telegram counts the positions in UTF-16 units.
   - The first tap saves the job as applied, and the button becomes "Undo 2". A tap on "Undo 2" removes the entry, if it is not sent to Job Raider yet. After that, the answer tells the user to change it in the app.
   - It saves the id of the last update with the entry in one atomic write. A restart must not use the same tap two times.
3. `sync`: for each entry that is not sent, calls `POST /api/applications/external` with `job_id`, `job_title`, `company`, `application_date` (the date of the tap), `application_method` (`Telegram digest`) and `metadata.source_url`. The `job_id` comes from the job catalog, by listing URL. If the URL is not in the catalog, the id is `telegram-` and a hash of the URL. A 2xx reply marks the entry as sent. All other results leave it for the next run.

### Part B: morning script `automation/wake/morning.sh`
1. Run `sync` after the backend is ready and before the webhook call. The digest of that day then knows the application.
2. Keep the webhook reply in a temporary file with mode 600. Run `attach` after a 2xx reply, then delete the file.
3. An error in `sync` or `attach` goes in the log. It never stops the digest, and it never causes a second digest. Each command has a 60-second limit.

### Part C: service and token
1. `make taps-up`, `make taps-down` and `make taps-status` control the user service `job-raider-taps`. Use the same pattern as `automation/n8n/n8n.sh`.
2. The service does not start on a computer that `device.sh` calls "desktop". Two listeners on one bot give Telegram error 409.
3. `make taps-token` asks for the bot token without echo and saves it in the folder `job-raider` of the user configuration folder, mode 600, next to the digest key. The user types the token. No agent reads or types it.
4. Without a token file, `attach` and `listen` stop with one clear log line, and the digest works as now.

## Constraints & Context
- The digest must arrive also when each part of this task fails.
- Do not change `automation/n8n/morning-digest.json` or the published workflow.
- Nothing calls `setWebhook`. A webhook on the bot stops `getUpdates`.
- The token is in each Telegram URL. HTTP libraries write the URL in logs and error texts. Turn that logging off, and log only the method name and the status code. Never log the chat id.
- State files go in `automation/wake/state/` (Git ignores it). Delete sent entries after 60 days.
- Telegram keeps a tap for 24 hours. If the laptop sleeps or is off for more than 24 hours, the tap is lost. The button then stays "Applied 2", so the user can see it.
- Telegram can leave the message out of a tap on an old digest. Then answer "This digest is too old. Mark the job in the app."
- Keep dry run as the default. Do not make LinkedIn auto-submit reachable.
- Never read `apps/backend-py/.env`, `apps/frontend-ts/.env.local`, `user_settings.json`, or the contents of any `data/` folder. The program can load `.env` into its own process for `API_KEY`. It never prints a value.
- Never run `scripts/mypy_gate.py --update`. No full host paths in tracked files.

## Out of Scope
- Other buttons, for example "Not interested".
- Applications that the user makes outside the digest.
- Changes to the 30-day repeat rule.

## Acceptance Criteria
The limits are set before the measurement. If a rule fails, report the numbers and stop; do not tune after the run.

- [ ] Tests first; record the number of failed tests before the change.
- [ ] R1. Buttons: 1, 5, 6 and 15 jobs give the correct number of buttons and rows. No jobs, or the message "the backend is not running", gives no Telegram call.
- [ ] R2. Taps: a tap saves the correct title, company and link, also with an emoji or `&` in a title before it, and with a company link in the block. A different chat changes nothing. Undo removes an entry that is not sent. The same update id two times has one effect. A tap without the message gives the "too old" answer.
- [ ] R3. Sync: each entry that is not sent gives one POST with the fields of Part A. 2xx marks it as sent. 401, 422, 500 and a stopped backend leave it, and the exit code is 0.
- [ ] R4. Morning script, in the style of `test_wake_task.py`: `sync` runs before the webhook and `attach` after it. If one of them fails or stops responding, there is one webhook call and the day marker is written.
- [ ] R5. Secrets: with a false token, no log, output or error text contains the token or the chat id, also after a connection error and after Telegram errors 401 and 409.
- [ ] R6. The listener uses at most 80 MB of memory after 10 minutes, and waits longer between tries when Telegram gives errors.
- [ ] Checks pass: black, ruff, mypy gate (0 new errors), full pytest.
- [ ] R7. Live, with the reviewer: the user saves the token and starts the service. The reviewer attaches the buttons to a test message with 2 false jobs. The user taps, undoes, and taps again. Each answer comes in 5 seconds or less. Then the reviewer deletes the false entry before a sync.
- [ ] L1 (user). The user taps "Applied" on a real digest job. After the next morning run, the Applications page shows the job as applied elsewhere, and the digest arrives once, at its usual time.
- [ ] `docs/usage.md` (with a mermaid diagram) and `CHANGELOG.md` describe the change.

## Status
`ready` (brief of 2026-12-15, new design of 2027-01-01; not started)
