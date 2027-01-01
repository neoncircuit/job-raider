# Handoff 2: Fixes for the "Applied" Buttons

The review of commit `747fefe` did not pass. Do not merge it. Continue on the branch `task/digest-applied-buttons` with new commits. The rules, the limits and the "Do not do these" list of `task.md` and `handoff.md` stay in force. Do not push.

```mermaid
flowchart LR
    F0[F0 Restore notes] --> F1[F1 Red test for each fault]
    F1 --> F2[F2 Fix the program]
    F2 --> F3[F3 Fix the morning script and the service]
    F3 --> F4[F4 Docs and task files]
    F4 --> F5[F5 Checks and report]
    F5 --> V[Reviewer runs the tests again]
```

## Faults that the reviewer measured
The reviewer ran the program of `747fefe` against a local server with a false token. The automated tests of the branch passed with all these faults.

| No. | Test | Result | Necessary result |
|---|---|---|---|
| 1 | Tap job 2 in the Monday digest. Then the Tuesday digest arrives. | The Tuesday digest shows "Undo 2" | "Applied 2" |
| 2 | Tap job 2 in the Monday digest and job 2 in the Tuesday digest | Only the Tuesday job is saved | Two jobs are saved |
| 3 | No taps for 45 seconds, then one tap | The answer comes after 10.4 seconds. The wait grows to 60 seconds. | 5 seconds or less |
| 4 | One tap without a message (old digest) | 2,324 answers in 5 seconds | One answer |
| 5 | A MyCareersFuture job with a company link | The company link is saved | The listing link (the first link) |
| 6 | A tap from an unknown chat, before the first `attach` | The tap is saved, and that chat becomes the permitted chat | Nothing is saved |
| 7 | `sync` runs while `listen` waits, then one tap | The sent entry becomes "not sent" again | The entry stays sent |
| 8 | The server closes the connection | `listen` stops with `RemoteDisconnected` | It logs the method and tries again |

## Causes and corrections

### Program
1. **Entries (1, 2).** The key of an entry is only the job number. Use the message id and the job number. The buttons of a message show only the entries of that message.
2. **Wait (3).** The program sleeps when there are no updates. No updates is the normal result of `getUpdates`, and Telegram already waits 50 seconds. Sleep only after an error, and go back to the short wait after a good reply.
3. **Update id (4).** The "too old" path and the "wrong data" paths set `last_update_id` but do not save it. The entry and the update id must be in the same write, and the write must come before the calls to Telegram.
4. **Listing link (5).** Remove the check for "careers" in the URL. `mycareersfuture.gov.sg` contains that word. The first link of the block is always the listing.
5. **Permitted chat (6).** Only `attach` sets it. Without it, save nothing.
6. **State file (7).** `listen` reads the state before its 50-second wait and then writes the old state. `attach` and `sync` also keep old state during a network call. Use one lock file (`fcntl.flock`). Hold the lock for read, change and write. Do not hold it during a network call. Read the state after the wait, not before it.
7. **Connection errors (8).** Catch `TimeoutError`, `http.client.HTTPException` and `OSError` in all three commands. This occurs each time the laptop wakes.
8. **Sent jobs.** After a sync, a job must show "Sent 2". A tap on it gives the answer "Already sent to Job Raider; change it in the app." and adds no entry. Now the button becomes "Applied 2" again, and a tap makes a second entry.
9. **Job id.** `JobListingStorage()` uses the relative folder `data/listings`. The Windows task starts the script in a different folder. So the catalog is not found, and the program makes an empty folder there. Give the full folder path of the backend. Read the catalog one time for each sync. If the catalog cannot be read, use the hash id.
10. **Date.** Use the date in Singapore (`Asia/Singapore`), not UTC.
11. **Environment file.** Use `python-dotenv` (already installed) and not a second parser. Take only `API_KEY`.
12. **Test code.** Remove `measure_listen_memory_peak` and the HTML parser from the program. Put the HTML parser in the test file.
13. A damaged state file must be kept with a different name before the program starts with an empty state.

### Morning script and service
1. Write the day marker before `attach`. If the script stops during `attach`, the catch-up task now sends a second digest.
2. Send the output of `sync` and `attach` to the log file of the day. Now it is lost.
3. The listener does not start again after a restart of Windows or WSL. This was a gap in the plan. `morning.sh` must start the service when the token file exists, the computer is not the desktop, and the service is not active. An error there does not stop the digest.
4. `taps.sh token` must refuse an empty token and keep the old file.

### Documentation and task files
1. `notes.md`: the reviewer's checks and the "Attempted Approaches" section were deleted. Restore the file from `main`, then add your results at the end.
2. `task.md`: the boxes of R2, R5, R6 and "Checks pass" are ticked, but these rules did not pass. Remove these ticks. Tick a rule only when a test measures its words.
3. `docs/usage.md`: the diagram shows that the listener does the sync. The morning script does it. Describe "Undo" and "Sent", the 24-hour limit, and a job on any site, not only on the company site. Remove "with a short wait".

## Tests
- Write one test for each of the 8 faults, and for corrections 8, 9 and 10 of the program and 1 to 3 of the script. Run them before the fix, and record the number that fail. All the fault tests must fail first.
- The tests for faults 3, 4, 7 and 8 must run `listen` as a process without `--once`. `--once` hides these faults.
- R4 also needs a test where `sync` and `attach` stop responding. Make the 60-second limit a setting, so that the test is fast.
- R5 also needs a stopped server and a dropped connection.
- R6: start `listen` as a process against the local server, and read `VmRSS` from `/proc/<pid>/status`. Do this once by hand for 10 minutes, and give the number. The reviewer measured 27 MB after 45 seconds. The 0 bytes in the first report were the growth of the test process, not the memory of the listener.
- Reset the class variables `api_status` and `telegram_errors` of the test server for each test.

## Checks
Run the same commands as CI, in `apps/backend-py`. In the first round, `black` failed on `tests/unit/test_telegram_taps.py`.

```bash
.venv/bin/black --check main.py scripts/ src/ tests/ ../../automation/wake/telegram_taps.py
```

```bash
.venv/bin/ruff check main.py scripts/ src/ tests/ ../../automation/wake/telegram_taps.py
```

Then run the mypy gate (not with `--update`) and the full pytest.

## Report
Add the results at the end of this file: the number of failed tests before the fix, a table with the 8 faults and the new result of each, the 10-minute memory number, the output of the four checks, each difference from this handoff, and the commit hashes. Switch the checkout back to `main` when you finish.

## Results (2027-01-01)

### Failed tests before the fix
The new tests ran against commit `747fefe`. **12** failed and **3** passed. The three that passed were fault 3 (the long poll hid the sleep), correction 10 (the Singapore date and the UTC date were the same), and the hang test (the old limit was 60 seconds and the fake sleep was 8 seconds). After fault 3 required an answer in 5 seconds or less, that test failed with an answer delay of 99.0 seconds. All 8 fault tests then failed.

### The 8 faults after the fix

| No. | Test | Result after the fix |
|---|---|---|
| 1 | Tap job 2 on Monday, then attach Tuesday | Tuesday shows Applied 2 |
| 2 | Tap job 2 on Monday and job 2 on Tuesday | Two jobs are saved |
| 3 | No tap for 45 seconds, then one tap, `listen` without `--once` | The answer comes in 5 seconds or less |
| 4 | One tap without a message, `listen` without `--once` | One "too old" answer |
| 5 | MyCareersFuture job with a company link | The listing link is saved |
| 6 | Tap from an unknown chat before `attach` | Nothing is saved |
| 7 | `sync` while `listen` waits, then one tap | The sent entry stays sent |
| 8 | The server closes the connection | `listen` stays up and records the next tap |

### Memory
`listen` ran as a process against a local server for 10 minutes. `VmRSS` from `/proc/<pid>/status` was **26708 kB** (limit 80 MB).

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

pytest:

```
3270 passed, 2 warnings in 295.05s (0:04:55)
```

### Differences from this handoff
- Correction 10 cannot tell the Singapore date from the UTC date when both calendars show the same day. The program uses `Asia/Singapore`.
- The hang test sets `DIGEST_TAPS_TIMEOUT_SEC` to 1 so the test does not wait 60 seconds.
- After `sync`, the program stores the message id, chat id and job count from `attach`, then calls `editMessageReplyMarkup` so the old digest shows Sent.
- Fault 3 makes the local server return an empty `getUpdates` reply at once, so a sleep on that path is visible.
- The 10-minute memory number is a hand measurement. A unit test measures the longer wait after Telegram errors.

### Commits
- `80e1c70` Merge branch `main` into `task/digest-applied-buttons`
- `09027cf` fix: correct Applied button state, wait, and morning taps
- This report is the next commit on the same branch.

R7 and L1 stay open. Nothing was pushed. No real Telegram message was sent. The digest webhook was not called. The bot token was not read.
