# Handoff 4: Correct the Telegram Address

The branch is merged into `main` at `5338474`. The live test R7 started on 2027-01-02 and stopped at once: the program cannot reach Telegram. This handoff has one fault and one small correction. The rules, the limits and the "Do not do these" list of `task.md` and `handoff.md` stay in force. Do not push.

```mermaid
flowchart LR
    G1[G1 Strict fake servers] --> G2[G2 Red tests]
    G2 --> G3[G3 Fix the address]
    G3 --> G4[G4 Restart in taps.sh up]
    G4 --> G5[G5 Checks and report]
    G5 --> V[Reviewer repeats R7]
```

## Start
The branch `task/digest-applied-buttons` is behind `main` by this handoff only. Go to the branch and run `git merge --ff-only main`. Then continue with new commits.

## The fault: the address has one slash too many
**Result of the live test:** each call to `getUpdates` gives HTTP 404. The token is correct: `getMe` with the same token gives 200, and the bot has no webhook.

**Cause:** `TelegramClient.__init__` in `automation/wake/telegram_taps.py` builds `https://api.telegram.org/bot/<token>/<method>`. Telegram needs `https://api.telegram.org/bot<token>/<method>`, with no slash between `bot` and the token.

**Why the tests did not find it:** the two fake servers read only the last part of the path. They accept each address.

**Correction:** remove that slash. Keep the meaning of `TELEGRAM_API_BASE`: a root that ends with `/bot`. The reviewer tried this change in a temporary copy with the real token, and `getUpdates` gave 200.

## The tests must find this fault
1. Make both fake servers strict (`_RecordingHandler` in `test_telegram_taps.py` and `_FaultHandler` in `test_telegram_taps_faults.py`). A Telegram method gets an answer only when the full path is `/bot<token>/<method>`, with the token of that test. A backend call gets an answer only at `/api/applications/external`. Each other path gets 404, as from the real servers.
2. Save the full path of each refused call. A test that does not expect a refused call must fail when there is one. Do not print the token.
3. Add one test that uses no `TELEGRAM_API_BASE`. It must show that the default address of a method is `https://api.telegram.org/bot<token>/<method>`. This test must not use the network.
4. Run the tests with the strict servers before you correct the address. Record which tests fail.

## Small correction: load new code
`taps.sh up` uses `systemctl --user start`. This does nothing when the listener runs, so the listener keeps the old code after an update. Use `systemctl --user restart` in its place. `morning.sh` calls `up` only when the listener is not active, so the morning run does not change. Add or change one test with the fake `systemctl`. In `docs/usage.md`, tell the user to run `make taps-up` after an update of the project.

## Checked by the reviewer, no change necessary
- The n8n webhook replies with the Telegram message: `message_id`, `chat`, `text` and `entities` are there.
- The program read all 14 jobs of the digest of 2027-01-01 with a title, a company and a link.
- The keyboard for 14 jobs has rows of 5, 5 and 4 buttons.

## Limits for this round
- The real token file is now on this laptop, and the real listener runs. Do not read the token. Do not stop, start or change the service `job-raider-taps`. Do not run `make taps-up`, `make taps-down` or `make taps-token`.
- Do not read, change or delete the files in `automation/wake/state`. The reviewer handles one false entry there.
- No test can use the real token file, the real state folder, the real service or the network.
- Do not send a Telegram message, and do not call the digest webhook.
- Change only the files that this handoff needs.

## Checks and report
Run black, ruff, the mypy gate (not `--update`) and the full pytest with the commands of `handoff-2.md`. The full pytest must pass two times one after the other, because an earlier fault showed only in some runs.

Add the results at the end of this file: the tests that failed before the fix, the output of the four checks, the two pytest results, each difference from this handoff, and the commit hashes. Commit your work, and switch the checkout back to `main`.

## Results (2027-01-02)

### Tests that failed before the fix
Strict fake servers were added while `TelegramClient` still used `f"{base}/{token}"`. Then only `tests/unit/test_telegram_taps.py`, `tests/unit/test_telegram_taps_faults.py` and `tests/unit/test_wake_task.py` were run:

```
19 failed, 9 passed, 20 errors in 48 tests collected
```

Every failure or error came from a Telegram call on `/bot/<token>/<method>` (refused with 404) instead of `/bot<token>/<method>`. The new test `test_default_telegram_method_url_has_no_slash_before_token` also failed for the same reason. Wake tests that do not call Telegram still passed.

### Checks
Run in `apps/backend-py`.

black:

```
All done!
473 files would be left unchanged.
```

ruff:

```
All checks passed!
```

mypy gate (not `--update`):

```
7 baseline errors are fixed. Run `python scripts/mypy_gate.py --update` to remove them.
mypy gate passed: 175 known errors, 0 new.
```

pytest (run 1):

```
3278 passed, 2 warnings in 413.24s (0:06:53)
```

pytest (run 2):

```
3278 passed, 2 warnings in 331.17s (0:05:31)
```

### Differences from this handoff
- `TelegramClient` sets `self._root` to `f"{base}{token}"` so the method URL is `…/bot<token>/<method>`.
- `_RecordingHandler` and `_FaultHandler` answer only `/bot<token>/<method>` and `/api/applications/external`; other paths get 404 and are listed in `refused_paths`; fixture teardown fails on unexpected refusals; token substrings are redacted in failure text.
- `test_default_telegram_method_url_has_no_slash_before_token` checks the default URL with no `TELEGRAM_API_BASE` and no network.
- `taps.sh up` runs `systemctl --user restart job-raider-taps` instead of `start`; fake `systemctl` supports `restart`; `test_taps_up_restarts_listener_service` checks log lines (not substrings inside `restart`).
- `test_morning_starts_taps_service_when_token_exists` expects `restart` in the fake log.
- `docs/usage.md` tells the user to run `make taps-up` after a project update.
- `test_secrets_not_in_output` passes the HTTP host base into `_env` for both API bases so `TELEGRAM_API_BASE` is not doubled to `…/bot/bot`.

### Commits
- `69325f8` Merge `main` into `task/digest-applied-buttons` (`git merge --ff-only main`)
- `92bdde6` fix: correct Telegram bot URL and restart taps on up

R7 stays open for the reviewer. Nothing was pushed. No real Telegram message was sent. The digest webhook was not called. The service `job-raider-taps` was not started, stopped or changed. The bot token was not read. Files in `automation/wake/state` were not read or changed.
