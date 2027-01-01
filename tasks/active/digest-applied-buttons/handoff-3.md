# Handoff 3: Last Fixes for the "Applied" Buttons

The review of `649219a` found that the 8 faults of `handoff-2.md` are corrected. It also found two new faults that stop the merge, and four small corrections. Continue on the branch `task/digest-applied-buttons` with new commits. The rules, the limits and the "Do not do these" list of `task.md` and `handoff.md` stay in force. Do not push.

```mermaid
flowchart LR
    G1[G1 Red tests] --> G2[G2 Fix faults 1 and 2]
    G2 --> G3[G3 Small corrections]
    G3 --> G4[G4 Checks and report]
    G4 --> V[Reviewer runs the tests again]
```

## Faults that stop the merge

### 1. One ordinary message to the bot starts an endless loop
**Test:** one update of the type `message` waits at the server. `listen` runs for 5 seconds.

**Result:** 2,609 calls to `getUpdates`, and `last_update_id` stays 0. The necessary result is 3 calls or less, and `last_update_id` is the id of that update.

**Cause:** `cmd_listen` uses only updates that have `callback_query`. It does not save the id of other updates, so the server gives the same update again at once. Telegram states that `allowed_updates` has no effect on updates from before the call, so this can occur at the first start.

**Correction:** save the id of each update, also when the program does not use it.

**Same loop, second cause:** a reply with status 200 that is not JSON, or that has no list in `result`, also gave 2,609 calls in 5 seconds. Use the error wait for such a reply. The necessary result is 5 calls or less in 5 seconds.

### 2. The tests change the real service of the user
**Test:** run `tests/unit/test_wake_task.py` with a `HOME` folder that contains a false token file.

**Result:** all 20 tests pass, but they write `.config/systemd/user/job-raider-taps.service` in that `HOME`. The state folder in this file is a temporary pytest folder. The tests also run the real `telegram_taps.py` with the default state folder (`automation/wake/state`).

**Effect:** after the user saves the token, each run of the test suite changes the real service file. After the next restart, the listener saves the taps in a temporary folder, and they are lost. `sync` can also send real taps to the real backend.

**Cause:** only `_run_morning` sets `JOB_RAIDER_TAPS_RUNNER` and `XDG_CONFIG_HOME`. Three other places in the file make their own environment and do not set them.

**Correction:** make the environment in one helper function, and use it in all four places. It must set `HOME`, `XDG_CONFIG_HOME`, `TELEGRAM_BOT_TOKEN_FILE`, `TELEGRAM_TAPS_STATE_DIR` and `JOB_RAIDER_TAPS_RUNNER` to temporary paths. Remove an inherited value of these variables first.

## Small corrections
1. `sync` marks the jobs as sent only after the last POST. If the 60-second limit stops it, no job is marked. Mark each job directly after its POST. The backend merges a second POST, so this does not make double applications now.
2. `sync` with no jobs to send takes about 7 seconds, because it reads the job catalog. Stop before that step when there is nothing to send.
3. `taps.sh token` must accept only letters, digits, `:`, `_` and `-`. A different character makes `attach` and `listen` stop with a Python error. Keep the old file when the token is refused.
4. `docs/usage.md`: `make taps-down` stops the listener only until the next morning run, because `morning.sh` starts it again. Tell the user how to stop it permanently: delete the token file, then run `make taps-down`. In `task.md`, correct the "Status" line, which still says "not started".

## Tests
- Write one test for each of the two causes of fault 1. Run `listen` as a process without `--once`.
- For fault 2, write a test that runs the wake tests in a separate pytest process with a false token in a temporary `HOME`. It must find no service file and no state file outside the temporary test folders. Do not use the real `HOME`. Make sure that this test does not start itself.
- Write one test for each of the small corrections 1, 2 and 3. For correction 1, use a slow server and stop `sync` after the first POST.
- Record which tests fail before the fix. All of them must fail first.

## Checks and report
Run black, ruff, the mypy gate and the full pytest with the commands of `handoff-2.md`. Add the results at the end of this file: the tests that failed before the fix, the two call counts of fault 1, the files that the test of fault 2 found before and after the fix, the output of the four checks, each difference from this handoff, and the commit hashes. Commit your work, and switch the checkout back to `main`.
