# Handoff 5: Recover Quickly After a Network Change

The reviewer merged handoff 4 into `main` at `9f89917`. The live test R7 then reached the real bot on 2027-01-02. The program recorded the taps correctly, but the answers came too late, because the laptop changed networks. This handoff corrects that. The rules, the limits and the "Do not do these" list of `task.md` and `handoff.md` stay in force, and so does the section "Limits for this round" of `handoff-4.md`. Do not push.

```mermaid
flowchart LR
    G1[G1 Red tests] --> G2[G2 Shorter wait for getUpdates]
    G2 --> G3[G3 Shorter error wait for network errors]
    G3 --> G4[G4 New tries in attach]
    G4 --> G5[G5 Checks and report]
    G5 --> V[Reviewer repeats R7]
```

## Start
Go to the branch `task/digest-applied-buttons`, run `git merge --ff-only main`, and continue with new commits.

## Results of the live test

| Time | Event |
|---|---|
| Before 14:17 | The test message was sent. The first `attach` failed with a network error, and the message had no buttons. The reviewer ran `attach` again, and it worked. |
| 14:18:38 | The listener started a new `getUpdates` call |
| 14:18:57 | The laptop disconnected from Wi-Fi. WSL lost the network for 4 seconds. |
| 14:19:38 | The call failed after its full time limit of 60 seconds |
| 14:19:40 | The next call gave the 4 taps that waited |
| 14:19:41 and 14:19:42 | `answerCallbackQuery` gave HTTP 400 for the first 2 taps, so the user saw no note |
| 14:27:32 | With a steady connection, one "Undo" tap arrived. The button changed after 0.7 seconds, and the note came after 1.4 seconds. |

No tap was lost. Two later `editMessageReplyMarkup` calls gave HTTP 400 because the buttons did not change. This is not a fault.

## Corrections
1. **Shorter wait for `getUpdates`.** When the network changes, the open connection does not get an answer or an error. The listener then waits for the full time limit. Change `LONG_POLL_SEC` from 50 to 10, and change the time limit of a Telegram call from `LONG_POLL_SEC + 10` to `LONG_POLL_SEC + 5`. Give the 5 a named constant.
2. **Shorter error wait for network errors.** The wait between tries can now increase to 60 seconds. Keep this for an HTTP error from Telegram. For a network error, the maximum is 10 seconds. `urllib.error.HTTPError` is also an `OSError`, so test for it first. After a good call, the wait goes back to 1 second, as now.
3. **New tries in `attach`.** `attach` calls `editMessageReplyMarkup` one time only. Try at most 3 times, with a wait of 2 seconds between the tries. Try again only after a network error, HTTP 429 or HTTP 5xx. Do not try again after a different HTTP 4xx. The full step must stay below the 60-second limit of `morning.sh`. After the last failure, write one clear log line and exit with 0.

Do not change the taps, the buttons, `sync` or `morning.sh`.

## Rules
The limits are set before the measurement. If a rule fails, report the numbers and stop.

- **N1.** A fake server accepts one `getUpdates` call and never answers it. A tap waits at the server. The listener answers the tap 20 seconds or less after the start of the call that gets no answer.
- **N2.** The server refuses connections for 30 seconds and then works again. The listener answers a waiting tap 12 seconds or less after the server works again.
- **N3.** `attach`: two network errors and then a good answer give a message with buttons. One HTTP 400 gives exactly one call. A server that never answers gives exit code 0 in less than 60 seconds.
- **N4.** HTTP 404 and HTTP 500 for `getUpdates` still make the wait longer, to a maximum of 60 seconds.
- **N5.** An idle listener makes 8 calls or less in 60 seconds, and a tap in this time gets its answer in 5 seconds or less.

Write a test for each rule. Tests of waiting times can call the function that calculates the wait, so that they stay short. N1 and N3 must use a real process and a server that does not answer. Record which tests fail before the correction.

No request thread of a fake server can continue after its test. Use the `stopped` event of `_FaultState`, and do not use `time.sleep` in a server thread.

## Checks and report
Update the text in `docs/usage.md`: after a network change, an answer can take about 20 seconds, and the tap is not lost. Update `CHANGELOG.md` if it gives a value that changed. In `task.md`, correct the "Status" line.

Run black, ruff, the mypy gate (not `--update`) and the full pytest two times, as in handoff 4. Add the results at the end of this file: the tests that failed before the correction, the measured time for each rule, the output of the checks, each difference from this handoff, and the commit hashes. Commit your work, and switch the checkout back to `main`.
