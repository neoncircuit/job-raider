# Scratchpad & Notes

## Observations
- 2026-12-15: the digest showed an Alphaeus role (MyCareersFuture) that the user applied for on MyCareersFuture on 2026-12-14. The user did not mark it in Job Raider, so `AppliedGuard` did not know it.
- `AppliedGuard` (`apps/backend-py/src/submission/applied_guard.py`) matches on job id, then listing URL, then company and title when one side has no URL. The `external` route also writes the applied tracker, which has no URL. So a repost with a new id and a new URL is recognized (checked on 2027-01-01 with false jobs).
- `POST /api/applications/external` records an application made elsewhere, joins it with an existing row, and updates the applied tracker. The Jobs page "I applied elsewhere" uses it.
- The digest webhook replies with the output of its last node. For a digest, that is the Telegram reply with `message_id`, `chat`, `text` and `entities`. `morning.sh` deletes this reply now.

## Checks of 2027-01-01 (reviewer)
- Sent digest of that day: 14 jobs, 14 numbered bold titles, 16 links (14 listings and 2 company links), 2,225 characters.
- Job ids in the catalog have up to 414 bytes (JSearch), and 70 of 2,067 have more than 61. Telegram permits 64 bytes of button data. So the button has the job number and not the job id.
- Button list in the Telegram node, n8n 2.50.20, false token, local server, 12 buttons:

| Form of the button parameter | Result |
|---|---|
| One expression for the full list | No buttons |
| One expression for the rows | No buttons |
| One expression for each row | No buttons |
| One expression for the buttons of each row | Buttons without text |

## Attempted Approaches
- Tap workflow in n8n with `getUpdates`: rejected, see `task.md`.
- One Send node for each number of jobs, with fixed buttons: rejected. It needs 15 nodes, and n8n still cannot read the taps.
- Token in the URL of an HTTP Request node: rejected. The token is then visible in the workflow and its run history.

## Results
- Handoff 2 (2027-01-01): before the fix, 12 of 15 new tests failed. After the wait test required an answer in 5 seconds, all 8 fault tests failed. After the fix, the 8 fault tests passed. The listener used 26708 kB after 10 minutes. black, ruff, the mypy gate (0 new) and pytest (3270 passed) passed. R7 and L1 stay open.
- Handoff 3 (2027-01-02): before the fix, 6 new tests failed. Fault 1 made 3367 and 4294 `getUpdates` calls in 5 seconds. After the fix the counts were 2 and 4. The wake tests wrote a service file in a temporary HOME before the fix, and wrote none after it. black, ruff, the mypy gate (0 new) and pytest (3276 passed) passed. R7 and L1 stay open.

## Blockers / Questions
- Not checked: if the bot has a webhook. `getUpdates` then gives error 409. The reviewer sees this in R7.
